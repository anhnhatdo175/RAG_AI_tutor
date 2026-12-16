<?php
// This file is part of the RAG AI tutor project (P3-06).

namespace local_aitutor;

defined('MOODLE_INTERNAL') || die();

global $CFG;
require_once($CFG->libdir . '/filelib.php');

/**
 * REST client for the tutoring service (lmsrag/service, P3-05).
 *
 * Moodle ids never leave Moodle as they are: users, teachers and courses are sent as
 * HMAC pseudonyms keyed with the idsalt setting.
 *
 * @package    local_aitutor
 * @license    http://www.gnu.org/copyleft/gpl.html GNU GPL v3 or later
 */
class client {
    /** Seconds to wait for calls made while a page is being built (ranking, class overview). */
    const QUICK_TIMEOUT = 20;

    /** @var string */
    protected $baseurl;

    /** @var string */
    protected $token;

    /** @var int seconds */
    protected $timeout;

    /**
     * Constructor; reads the plugin settings unless values are given.
     *
     * @param string|null $baseurl
     * @param string|null $token
     * @param int|null $timeout
     * @throws client_exception when the URL or token is not set
     */
    public function __construct(?string $baseurl = null, ?string $token = null, ?int $timeout = null) {
        $config = get_config('local_aitutor');
        $this->baseurl = rtrim((string)($baseurl ?? ($config->serviceurl ?? '')), '/');
        $this->token = (string)($token ?? ($config->servicetoken ?? ''));
        $this->timeout = max(5, (int)($timeout ?? ($config->timeout ?? 300)));
        if ($this->baseurl === '' || $this->token === '') {
            throw new client_exception('notconfigured');
        }
    }

    /**
     * Pseudonym sent to the service instead of a Moodle id.
     *
     * @param string $kind user, course
     * @param int $id Moodle id
     * @return string
     * @throws client_exception when the salt is not set
     */
    public static function pseudonym(string $kind, int $id): string {
        $salt = (string)get_config('local_aitutor', 'idsalt');
        if ($salt === '') {
            throw new client_exception('nosalt');
        }
        return 'moodle-' . substr(hash_hmac('sha256', $kind . ':' . $id, $salt), 0, 32);
    }

    /**
     * GET /health (no token).
     *
     * @param int|null $timeout seconds, instead of the timeout setting
     * @return array
     */
    public function health(?int $timeout = null): array {
        return $this->request('GET', '/health', null, false, $timeout);
    }

    public function topics(): array {
        return $this->request('GET', '/topics')['skills'] ?? [];
    }

    public function topic(int $teacherid, int $courseid, string $skill, bool $open): array {
        $response = $this->request('POST', $open ? '/topics/open' : '/topics/close', [
            'teacher_id' => self::pseudonym('user', $teacherid),
            'course_id' => self::pseudonym('course', $courseid),
            'skill_tag' => $skill,
        ]);
        if (!is_array($response['tasks'] ?? null) || !is_array($response['closed_ids'] ?? null)) {
            throw new client_exception('badresponse', 'Invalid topic response');
        }
        return $response;
    }

    /**
     * GET /skills: canonical skills with mapped source exercises in the active corpus.
     *
     * @return string[]
     * @throws client_exception
     */
    public function skills(): array {
        return array_map('strval', array_keys($this->catalog()));
    }

    /**
     * GET /skills with what a generation round can do with each skill: its gradable bank exercises and the levels
     * the generator may be asked for. An older service sends the skills only; their entries are then null.
     *
     * @return array<string, array|null> tag => ['bank' => int, 'levels' => int[]] or null, sorted by tag
     */
    public function catalog(): array {
        $response = $this->request('GET', '/skills');
        if (!isset($response['skills']) || !is_array($response['skills'])) {
            throw new client_exception('badresponse', 'Missing skills list');
        }
        foreach ($response['skills'] as $skill) {
            if (!is_string($skill)) {
                throw new client_exception('badresponse', 'Invalid skills list');
            }
        }
        $info = [];
        foreach (is_array($response['catalog'] ?? null) ? $response['catalog'] : [] as $entry) {
            if (is_array($entry) && is_string($entry['skill_tag'] ?? null)) {
                $levels = array_values(array_filter(array_map('intval', (array)($entry['levels'] ?? [])),
                    static fn(int $level): bool => $level >= 1 && $level <= 5));
                $info[trim($entry['skill_tag'])] = ['bank' => max(0, (int)($entry['bank'] ?? 0)), 'levels' => $levels];
            }
        }
        $skills = array_values(array_unique(array_filter(array_map('trim', $response['skills']), 'strlen')));
        sort($skills, SORT_NATURAL | SORT_FLAG_CASE);
        $catalog = [];
        foreach ($skills as $skill) {
            $catalog[$skill] = $info[$skill] ?? null;
        }
        return $catalog;
    }

    /**
     * POST /rounds: one generation round for the class (vòng sinh). The service counts, for each learner, the
     * unseen tasks of the class pool whose predicted success is in the ZPD band; the learners short of them are
     * grouped by mastery (at most three groups), and a group gets new tasks only at a level the generator's
     * measured difficulty curve reaches; the bank serves the others. The first round of a skill adds its
     * gradable bank exercises to the class pool (approved: they have an answer key).
     *
     * @param int $teacherid Moodle user id of the teacher
     * @param int $courseid Moodle course id
     * @param string $skilltag
     * @param int[] $userids Moodle user ids of the class's learners
     * @param int $pergroup tasks per group, 1..10
     * @param string $mode practice or socratic
     * @return array ['plan' => round plan, 'tasks' => bank tasks of the pool and the new drafts]
     */
    public function round(int $teacherid, int $courseid, string $skilltag, array $userids, int $pergroup = 5,
            string $mode = 'practice'): array {
        $aliases = [];
        foreach ($userids as $userid) {
            $aliases[self::pseudonym('user', (int)$userid)] = true;
        }
        $response = $this->request('POST', '/rounds', [
            'teacher_id' => self::pseudonym('user', $teacherid),
            'course_id' => self::pseudonym('course', $courseid),
            'skill_tag' => $skilltag,
            'user_ids' => array_slice(array_keys($aliases), 0, 500),
            'tasks_per_group' => max(1, min(10, $pergroup)),
            'mode' => $mode === 'socratic' ? 'socratic' : 'practice',
        ]);
        return ['plan' => $response['plan'] ?? [], 'tasks' => $response['tasks'] ?? []];
    }

    /**
     * GET /tasks/{id}/review: the answer key for a teacher editing an unapproved task.
     *
     * @param string $taskid
     * @return string|null
     * @throws client_exception
     */
    public function review_answer_key(string $taskid): ?string {
        $response = $this->request('GET', '/tasks/' . rawurlencode($taskid) . '/review');
        if (!array_key_exists('answer_key', $response) ||
                ($response['answer_key'] !== null && !is_string($response['answer_key']))) {
            throw new client_exception('badresponse', 'Missing or invalid answer key');
        }
        return $response['answer_key'];
    }

    /**
     * POST /tasks/{id}/review.
     *
     * @param string $taskid
     * @param string $action approve, edit or reject (a generated task); hide or show (a bank exercise of the class pool)
     * @param array|null $edit prompt, hints, personalization_reason, answer_key
     * @return array the reviewed public task
     */
    public function review(string $taskid, string $action, ?array $edit = null): array {
        $body = ['action' => $action];
        if ($edit !== null) {
            $body['edit'] = $edit;
        }
        $response = $this->request('POST', '/tasks/' . rawurlencode($taskid) . '/review', $body);
        return $response['task'] ?? [];
    }

    /**
     * DELETE /tasks/{id}: a generated task that no learner has answered (the service refuses one with answers, and
     * a bank exercise, with HTTP 409).
     *
     * @param string $taskid
     * @return void
     * @throws client_exception
     */
    public function delete_task(string $taskid): void {
        $this->request('DELETE', '/tasks/' . rawurlencode($taskid));
    }

    /**
     * POST /submit; graded on the service, which owns the answer key.
     *
     * @param int $userid Moodle user id
     * @param string $taskid
     * @param string $answer
     * @param string $idempotencykey same key returns the stored result
     * @param int $rtms response time in ms
     * @return array status, correct, score, feedback, mastery_before, mastery_after
     */
    public function submit(int $userid, string $taskid, string $answer, string $idempotencykey, int $rtms = 0): array {
        return $this->request('POST', '/submit', [
            'user_id' => self::pseudonym('user', $userid),
            'task_id' => $taskid,
            'answer' => $answer,
            'idempotency_key' => $idempotencykey,
            'rt_ms' => max(0, $rtms),
        ]);
    }

    /**
     * GET /profile/{user_id}.
     *
     * @param int $userid Moodle user id
     * @return array
     */
    public function profile(int $userid): array {
        return $this->request('GET', '/profile/' . rawurlencode(self::pseudonym('user', $userid)));
    }

    /**
     * POST /sync with already pseudonymised events.
     *
     * @param array $events list of user_id, task_id, answer, idempotency_key, rt_ms
     * @return array accepted, rejected, results
     */
    public function sync(array $events): array {
        return $this->request('POST', '/sync', ['events' => array_values($events)]);
    }

    /**
     * GET /tasks/{id}: the public task with its mode, Socratic question and citations.
     *
     * @param string $taskid
     * @return array
     */
    public function get_task(string $taskid): array {
        $response = $this->request('GET', '/tasks/' . rawurlencode($taskid), null, true, self::QUICK_TIMEOUT);
        return $response['task'] ?? [];
    }

    /**
     * POST /tasks/rank: order approved course tasks using the active service's Layer 4 ranker.
     *
     * Tasks the service cannot offer (not approved, already answered) come back in "skipped".
     *
     * @param int $userid Moodle user id
     * @param string[] $taskids candidate task ids
     * @param int $k how many to return
     * @return array list of task_id, skill_tag, difficulty, score, reason
     */
    public function rank_tasks(int $userid, array $taskids, int $k = 3, ?int $courseid = null,
            ?string $viewid = null): array {
        $taskids = array_values(array_unique(array_map('strval', $taskids)));
        if (!$taskids) {
            return [];
        }
        $response = $this->request('POST', '/tasks/rank', [
            'user_id' => self::pseudonym('user', $userid),
            'course_id' => $courseid !== null ? self::pseudonym('course', $courseid) : null,
            'view_id' => $viewid,
            'task_ids' => array_slice($taskids, 0, 2000),
            'k' => max(1, min(2000, $k)),
        ], true, self::QUICK_TIMEOUT);
        return $response['ranked'] ?? [];
    }

    public function record_choice(int $userid, int $courseid, string $viewid, string $taskid): void {
        $this->request('POST', '/recommendations/select', [
            'user_id' => self::pseudonym('user', $userid),
            'course_id' => self::pseudonym('course', $courseid),
            'view_id' => $viewid, 'task_id' => $taskid,
        ], true, self::QUICK_TIMEOUT);
    }

    /**
     * POST /profiles: mastery of several learners at once (class overview).
     *
     * @param int[] $userids Moodle user ids
     * @param string[]|null $skills restrict the mastery map to these skills
     * @return array Moodle user id => summary (mastery, attempts_by_skill, total_attempts, variance)
     */
    public function profiles(array $userids, ?array $skills = null): array {
        $byalias = [];
        foreach ($userids as $userid) {
            $byalias[self::pseudonym('user', (int)$userid)] = (int)$userid;
        }
        if (!$byalias) {
            return [];
        }
        $result = [];
        foreach (array_chunk(array_keys($byalias), 500) as $chunk) {
            $body = ['user_ids' => $chunk];
            if ($skills !== null) {
                $body['skills'] = array_values(array_slice(array_unique(array_map('strval', $skills)), 0, 200));
            }
            $response = $this->request('POST', '/profiles', $body, true, self::QUICK_TIMEOUT);
            foreach ($response['profiles'] ?? [] as $profile) {
                $alias = (string)($profile['user_id'] ?? '');
                if (isset($byalias[$alias])) {
                    $result[$byalias[$alias]] = $profile;
                }
            }
        }
        return $result;
    }

    /**
     * POST /tutor: one learner message in a Socratic session; the service grades it and answers
     * with the next question, a hint, or a closing message.
     *
     * @param int $userid Moodle user id
     * @param string $taskid
     * @param string $sessionid
     * @param string $message
     * @return array status, complete, turn_index, question, hint, message
     */
    public function tutor(int $userid, string $taskid, string $sessionid, string $message): array {
        return $this->request('POST', '/tutor', [
            'user_id' => self::pseudonym('user', $userid),
            'task_id' => $taskid,
            'session_id' => $sessionid,
            'message' => $message,
        ]);
    }

    /**
     * Send one request and decode the JSON answer.
     *
     * @param string $method GET or POST
     * @param string $path
     * @param array|null $body
     * @param bool $auth send the Bearer token
     * @param int|null $timeout seconds, instead of the timeout setting
     * @return array
     * @throws client_exception
     */
    protected function request(string $method, string $path, ?array $body = null, bool $auth = true,
            ?int $timeout = null): array {
        // The URL is set by a site administrator only; the service usually runs on the
        // Docker host (host.docker.internal, a private address on port 8800), which
        // Moodle's default cURL blocklist would refuse.
        $curl = new \curl(['ignoresecurity' => true]);
        $headers = ['Accept: application/json'];
        if ($auth) {
            $headers[] = 'Authorization: Bearer ' . $this->token;
        }
        $options = [
            'CURLOPT_TIMEOUT' => $timeout === null ? $this->timeout : min($this->timeout, max(5, $timeout)),
            'CURLOPT_CONNECTTIMEOUT' => 10,
        ];
        $url = $this->baseurl . $path;

        if ($method === 'GET') {
            $curl->setHeader($headers);
            $raw = $curl->get($url, [], $options);
        } else if ($method === 'DELETE') {
            $curl->setHeader($headers);
            $raw = $curl->delete($url, [], $options);
        } else {
            $headers[] = 'Content-Type: application/json';
            $curl->setHeader($headers);
            $raw = $curl->post($url, json_encode($body, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES), $options);
        }

        if ($curl->get_errno()) {
            throw new client_exception('unreachable', (string)$curl->error);
        }
        $info = $curl->get_info();
        $status = (int)($info['http_code'] ?? 0);
        $data = json_decode((string)$raw, true);

        if ($status < 200 || $status >= 300) {
            $detail = (string)$raw;
            if (is_array($data) && array_key_exists('detail', $data)) {
                $detail = is_string($data['detail']) ? $data['detail'] : json_encode($data['detail']);
            }
            throw new client_exception('httperror', $status . ': ' . \core_text::substr($detail, 0, 500), $status);
        }
        if (!is_array($data)) {
            throw new client_exception('badresponse', \core_text::substr((string)$raw, 0, 200));
        }
        return $data;
    }
}
