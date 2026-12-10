<?php
// This file is part of the RAG AI tutor project (P3-06).

namespace local_aitutor;

/**
 * Moodle-side records: tasks known to a course and learner attempts.
 *
 * @package    local_aitutor
 * @license    http://www.gnu.org/copyleft/gpl.html GNU GPL v3 or later
 */
class store {
    /** Quintile centres of the normalized difficulty rank used by the v2 exercise bank. */
    const LEVELS = [1 => 0.1, 2 => 0.3, 3 => 0.5, 4 => 0.7, 5 => 0.9];

    /** Task ids of bank exercises in the class pool start with this (the service's /rounds). */
    const BANK_PREFIX = 'bank-';

    /**
     * Whether a task is a bank exercise of the class pool (approved by the service, nothing to review).
     *
     * @param string $taskid
     * @return bool
     */
    public static function is_bank(string $taskid): bool {
        return strpos($taskid, self::BANK_PREFIX) === 0;
    }

    /**
     * SQL condition that leaves out the bank exercises of the class pool (the teacher's review list).
     *
     * @return array [sql, params]
     */
    public static function not_bank_sql(): array {
        global $DB;
        return [$DB->sql_like('taskid', ':bankprefix', true, true, true), ['bankprefix' => self::BANK_PREFIX . '%']];
    }

    /**
     * Badge for a bank exercise, empty for a generated task.
     *
     * @param string $taskid
     * @return string HTML
     */
    public static function bank_badge(string $taskid): string {
        return self::is_bank($taskid)
            ? self::badge(get_string('source_bank', 'local_aitutor'), 'secondary', 'me-1 mr-1') . ' '
            : '';
    }

    /**
     * What a generation round did, in words: who lacked tasks, and what each group got.
     *
     * @param array $plan the plan returned by /rounds
     * @param int $new generated tasks
     * @param int $review generated tasks that need the teacher before approval
     * @param int $bank bank exercises in the class pool
     * @return string
     */
    public static function round_summary(array $plan, int $new, int $review, int $bank): string {
        $text = get_string('roundsummary', 'local_aitutor', (object)[
            'lacking' => (int)($plan['lacking'] ?? 0),
            'size' => (int)($plan['class_size'] ?? 0),
            'bank' => $bank,
            'new' => $new,
            'review' => $review,
        ]);
        foreach ($plan['groups'] ?? [] as $group) {
            $a = (object)[
                'learners' => (int)($group['learners'] ?? 0),
                'dstar' => format_float((float)($group['d_star'] ?? 0), 2),
                'level' => (int)($group['level'] ?? 0),
                'count' => (int)($group['count'] ?? 0),
            ];
            if (($group['action'] ?? '') === 'generate' && ($group['reason'] ?? '') === 'no_bank') {
                $text .= ' ' . get_string('roundgroup_nobank', 'local_aitutor', $a);
            } else if (($group['action'] ?? '') === 'generate') {
                $text .= ' ' . get_string('roundgroup_generate', 'local_aitutor', $a);
            } else if (($group['reason'] ?? '') === 'no_source') {
                $text .= ' ' . get_string('roundgroup_nosource', 'local_aitutor', $a);
            } else if (($group['reason'] ?? '') === 'no_curve') {
                $text .= ' ' . get_string('roundgroup_nocurve', 'local_aitutor', $a);
            } else {
                $text .= ' ' . get_string('roundgroup_bank', 'local_aitutor', $a);
            }
        }
        return $text;
    }

    /**
     * Service difficulty for a level 1..5.
     *
     * @param int $level
     * @return float
     */
    public static function difficulty_for_level(int $level): float {
        return self::LEVELS[min(5, max(1, $level))];
    }

    /**
     * Nearest level 1..5 for a service difficulty.
     *
     * @param float $difficulty
     * @return int
     */
    public static function level_for_difficulty(float $difficulty): int {
        $best = 1;
        foreach (self::LEVELS as $level => $value) {
            if (abs($difficulty - $value) < abs($difficulty - self::LEVELS[$best])) {
                $best = $level;
            }
        }
        return $best;
    }

    /**
     * Level label for a service difficulty, as in the generate form: "2 (medium)".
     *
     * @param float $difficulty
     * @return string
     */
    public static function level_label(float $difficulty): string {
        return get_string('level' . self::level_for_difficulty($difficulty), 'local_aitutor');
    }

    /**
     * Key that makes two task prompts equal when they differ only in case or spacing.
     *
     * @param string $prompt
     * @return string empty for an empty prompt
     */
    public static function prompt_key(string $prompt): string {
        return \core_text::strtolower(trim(preg_replace('/\s+/u', ' ', $prompt)));
    }

    /**
     * Insert or update a task returned by /generate or /review.
     *
     * @param int $courseid
     * @param array $task public task from the service
     * @param int $userid teacher who created it
     * @return \stdClass the stored record
     */
    public static function save_task(int $courseid, array $task, int $userid): \stdClass {
        global $DB;
        $now = time();
        $record = $DB->get_record('local_aitutor_task', ['taskid' => $task['task_id']]);
        $question = $task['tutor_turn']['question'] ?? null;
        $fields = [
            'itemid' => (string)($task['item_id'] ?? ''),
            'skilltag' => (string)($task['skill_tag'] ?? ''),
            'difficulty' => (float)($task['difficulty'] ?? 0),
            'prompt' => (string)($task['prompt'] ?? ''),
            'hints' => json_encode(array_values($task['hints'] ?? []), JSON_UNESCAPED_UNICODE),
            'reason' => (string)($task['personalization_reason'] ?? ''),
            'docids' => json_encode(array_values($task['supporting_doc_ids'] ?? []), JSON_UNESCAPED_UNICODE),
            'mode' => ($task['mode'] ?? '') === 'socratic' ? 'socratic' : 'practice',
            'question' => is_string($question) ? $question : null,
            'citations' => json_encode(array_values($task['citations'] ?? []), JSON_UNESCAPED_UNICODE),
            'status' => (string)($task['status'] ?? 'draft'),
            'timemodified' => $now,
        ];
        if ($record && !array_key_exists('citations', $task)) {
            // An older service answer without citations must not erase the stored ones.
            unset($fields['citations']);
        }
        if ($record) {
            foreach ($fields as $name => $value) {
                $record->$name = $value;
            }
            $DB->update_record('local_aitutor_task', $record);
            return $record;
        }
        $record = (object)($fields + [
            'courseid' => $courseid,
            'taskid' => (string)$task['task_id'],
            'createdby' => $userid,
            'timecreated' => $now,
        ]);
        $record->id = $DB->insert_record('local_aitutor_task', $record);
        return $record;
    }

    /**
     * Store a learner answer before it is sent, so nothing is lost if the service is down.
     * The same idempotency key always maps to the same row.
     *
     * @param int $courseid
     * @param int $userid
     * @param string $taskid
     * @param string $key idempotency key
     * @param string $answer
     * @param int $rtms
     * @param string $source practice or quiz
     * @return \stdClass
     */
    public static function record_attempt(int $courseid, int $userid, string $taskid, string $key,
            string $answer, int $rtms, string $source = 'practice'): \stdClass {
        global $DB;
        $existing = $DB->get_record('local_aitutor_attempt', ['idempotencykey' => $key]);
        if ($existing) {
            return $existing;
        }
        $now = time();
        $record = (object)[
            'courseid' => $courseid,
            'userid' => $userid,
            'taskid' => $taskid,
            'idempotencykey' => $key,
            'source' => $source,
            'answer' => $answer,
            'rtms' => max(0, $rtms),
            'status' => 'pending',
            'timecreated' => $now,
            'timemodified' => $now,
        ];
        $record->id = $DB->insert_record('local_aitutor_attempt', $record);
        return $record;
    }

    /**
     * Copy a /submit or /sync result onto the attempt row.
     *
     * @param \stdClass $attempt
     * @param array $result
     * @return \stdClass
     */
    public static function apply_result(\stdClass $attempt, array $result): \stdClass {
        global $DB;
        $attempt->status = (string)($result['status'] ?? 'graded');
        $attempt->correct = isset($result['correct']) ? (int)(bool)$result['correct'] : null;
        $attempt->score = isset($result['score']) ? (float)$result['score'] : null;
        $attempt->feedback = (string)($result['feedback'] ?? '');
        $attempt->masterybefore = isset($result['mastery_before']) ? json_encode($result['mastery_before']) : null;
        $attempt->masteryafter = isset($result['mastery_after']) ? json_encode($result['mastery_after']) : null;
        $attempt->error = isset($result['error']) ? (string)$result['error'] : null;
        $attempt->timemodified = time();
        $DB->update_record('local_aitutor_attempt', $attempt);
        return $attempt;
    }

    /**
     * Mark an attempt as refused by the service (it will not be retried).
     *
     * @param \stdClass $attempt
     * @param string $error
     * @return \stdClass
     */
    public static function reject_attempt(\stdClass $attempt, string $error): \stdClass {
        global $DB;
        $attempt->status = 'rejected';
        $attempt->error = $error;
        $attempt->timemodified = time();
        $DB->update_record('local_aitutor_attempt', $attempt);
        return $attempt;
    }

    /**
     * The attempt that counts for a learner on a task: the latest graded one, else the latest pending one.
     *
     * The service applies one answer per learner and task to the learner state and refuses later ones
     * ("task was already applied to learner state"), so once such an attempt exists the task is done.
     *
     * @param int $userid
     * @param string $taskid
     * @return \stdClass|null
     */
    public static function counted_attempt(int $userid, string $taskid): ?\stdClass {
        global $DB;
        foreach (['graded', 'pending'] as $status) {
            $rows = $DB->get_records('local_aitutor_attempt',
                ['userid' => $userid, 'taskid' => $taskid, 'status' => $status], 'timecreated DESC, id DESC', '*', 0, 1);
            if ($rows) {
                return reset($rows);
            }
        }
        return null;
    }

    /**
     * Decode a JSON list or map stored in a text column.
     *
     * @param string|null $json
     * @return array
     */
    public static function decode(?string $json): array {
        if ($json === null || $json === '') {
            return [];
        }
        $value = json_decode($json, true);
        return is_array($value) ? $value : [];
    }

    /**
     * Bootstrap badge for a task or attempt status.
     *
     * @param string $status
     * @return string HTML
     */
    public static function status_badge(string $status): string {
        $classes = [
            'approved' => 'success', 'graded' => 'success',
            'draft' => 'secondary', 'pending' => 'secondary', 'processing' => 'info',
            'needs_review' => 'warning', 'rejected' => 'danger',
        ];
        $colour = $classes[$status] ?? 'secondary';
        $label = get_string_manager()->string_exists('status_' . $status, 'local_aitutor')
            ? get_string('status_' . $status, 'local_aitutor') : s($status);
        return self::badge($label, $colour);
    }

    /**
     * A badge readable on every theme colour: dark text on the light colours, white on the others.
     * Both class names are set, so it works with the Bootstrap 4 (Moodle 4.5) and Bootstrap 5 (Moodle 5) themes.
     *
     * @param string $text already escaped HTML
     * @param string $colour success, danger, primary, secondary, warning, info, light
     * @param string $extra more classes
     * @return string HTML
     */
    public static function badge(string $text, string $colour, string $extra = ''): string {
        $dark = in_array($colour, ['secondary', 'warning', 'info', 'light'], true) ? ' text-dark' : '';
        return \html_writer::span($text, trim("badge bg-{$colour} badge-{$colour}{$dark} {$extra}"));
    }

    /**
     * Badge for a task's mode: practice or Socratic.
     *
     * @param string|null $mode
     * @return string HTML
     */
    public static function mode_badge(?string $mode): string {
        $socratic = $mode === 'socratic';
        return \html_writer::span(get_string($socratic ? 'mode_socratic' : 'mode_practice', 'local_aitutor'),
            'badge ' . ($socratic ? 'bg-info text-dark' : 'bg-light text-dark border'));
    }

    /**
     * The sources a task is grounded on (Layer 3 retrieval).
     *
     * Learners see only the source and topic: a cited worked example carries its own solution, which
     * can be close to the answer of the task. Teachers also see an excerpt of each chunk to check
     * the grounding while reviewing.
     *
     * @param \stdClass $task
     * @param bool $excerpts show the chunk excerpts (teacher)
     * @return string HTML, empty when the task has no citation
     */
    public static function citations_html(\stdClass $task, bool $excerpts): string {
        $citations = self::decode($task->citations ?? null);
        if (!$citations) {
            $docids = self::decode($task->docids ?? null);
            if (!$docids) {
                return '';
            }
            return \html_writer::div(get_string('sources', 'local_aitutor') . ': ' .
                implode(', ', array_map(fn($id) => \html_writer::tag('code', s((string)$id)), $docids)));
        }
        $labels = [];
        foreach ($citations as $citation) {
            $label = s((string)($citation['source'] ?? ''));
            if (!empty($citation['topic_label'])) {
                $label .= ' · ' . s((string)$citation['topic_label']);
            }
            $labels[$label] = true;
        }
        $html = \html_writer::div(get_string('sources', 'local_aitutor') . ': ' . implode('; ', array_keys($labels)));
        if ($excerpts) {
            $items = '';
            foreach ($citations as $citation) {
                $head = \html_writer::tag('code', s((string)($citation['chunk_id'] ?? ''))) . ' ' .
                    s((string)($citation['source'] ?? ''));
                if (!empty($citation['content_type'])) {
                    $head .= ' (' . s((string)$citation['content_type']) . ')';
                }
                $items .= \html_writer::tag('li', $head . \html_writer::div(s((string)($citation['text'] ?? '')),
                    'text-muted small'));
            }
            $html .= \html_writer::tag('details', \html_writer::tag('summary', get_string('citationexcerpts',
                'local_aitutor', count($citations))) . \html_writer::tag('ul', $items, ['class' => 'mb-0']),
                ['class' => 'small']);
        }
        return $html;
    }

    /**
     * ZPD band of a ranked task. The service names it (v2: from the predicted success p_hat and the ZPD band
     * [0.5, 0.8]); an older service without that field falls back to the v1 rule on delta.
     *
     * @param array $reason the reason of one /tasks/rank row
     * @return string language string suffix: in, near, stretch, easy, hard
     */
    public static function reason_band(array $reason): string {
        $band = (string)($reason['zpd_band'] ?? '');
        if (in_array($band, ['in', 'near', 'stretch', 'easy', 'hard'], true)) {
            return $band;
        }
        return self::zpd_band((float)($reason['delta'] ?? 0));
    }

    /**
     * ZPD band of the v1 service, with the thresholds of zpd_score in its Layer 4 (Bảng 2.4).
     *
     * @param float $delta task difficulty minus learner mastery
     * @return string language string suffix: in, near, stretch, easy, hard
     */
    public static function zpd_band(float $delta): string {
        if ($delta >= 0.05 && $delta <= 0.30) {
            return 'in';
        }
        if ($delta >= -0.10 && $delta < 0.05) {
            return 'near';
        }
        if ($delta > 0.30 && $delta <= 0.50) {
            return 'stretch';
        }
        return $delta < -0.10 ? 'easy' : 'hard';
    }

    /**
     * Why /tasks/rank put a task where it is, in words.
     *
     * @param array $ranked one row of /tasks/rank
     * @return string HTML
     */
    public static function rank_reason(array $ranked): string {
        $reason = $ranked['reason'] ?? [];
        $delta = (float)($reason['delta'] ?? 0);
        $band = self::reason_band($reason);
        $colours = ['in' => 'success', 'near' => 'primary', 'stretch' => 'warning', 'easy' => 'secondary',
            'hard' => 'danger'];
        $text = get_string('rankreason', 'local_aitutor', (object)[
            'skill' => s((string)($ranked['skill_tag'] ?? '')),
            'mastery' => format_float((float)($reason['mastery'] ?? 0.5), 2),
            'difficulty' => format_float((float)($ranked['difficulty'] ?? 0), 2),
            'delta' => sprintf('%+.2f', $delta),
            'phat' => round(100 * (float)($reason['p_hat'] ?? 0)) . '%',
        ]);
        $html = self::badge(get_string('zpd_' . $band, 'local_aitutor'), $colours[$band], 'me-1 mr-1') . $text;
        if (!empty($reason['cold_start'])) {
            $html .= ' ' . \html_writer::span(get_string('rankcoldstart', 'local_aitutor'), 'text-muted');
        }
        return $html;
    }

    /**
     * The same reason in a learner's words: how hard the task is for them and their chance of success.
     * The difference Δ and the model terms stay on the teacher's side (rank_reason).
     *
     * @param array $ranked one row of /tasks/rank
     * @return string HTML
     */
    public static function rank_summary(array $ranked): string {
        $reason = $ranked['reason'] ?? [];
        $band = self::reason_band($reason);
        $colours = ['in' => 'success', 'near' => 'primary', 'stretch' => 'warning', 'easy' => 'secondary',
            'hard' => 'danger'];
        $chance = get_string('chance', 'local_aitutor', round(100 * (float)($reason['p_hat'] ?? 0)) . '%');
        $detail = get_string('rankdetail', 'local_aitutor', (object)[
            'skill' => s((string)($ranked['skill_tag'] ?? '')),
            'mastery' => format_float((float)($reason['mastery'] ?? 0.5), 2),
            'difficulty' => format_float((float)($ranked['difficulty'] ?? 0), 2),
        ]);
        return self::badge(get_string('zpd_' . $band, 'local_aitutor'), $colours[$band], 'me-1 mr-1') .
            \html_writer::span($chance, 'fw-semibold font-weight-bold') . ' ' .
            \html_writer::span('· ' . $detail, 'text-muted');
    }

    /**
     * Badge for the mode of a task, shown only when it is not the default practice mode.
     *
     * @param string|null $mode
     * @return string HTML, empty for a practice task
     */
    public static function socratic_badge(?string $mode): string {
        return $mode === 'socratic' ? self::mode_badge($mode) . ' ' : '';
    }

    /**
     * Badge for the result of a learner's latest attempt on a task.
     *
     * @param \stdClass|null $attempt
     * @return string HTML
     */
    public static function result_badge(?\stdClass $attempt): string {
        if (!$attempt) {
            return \html_writer::span(get_string('notstarted', 'local_aitutor'), 'text-muted');
        }
        if ($attempt->status === 'graded') {
            return $attempt->correct
                ? \html_writer::span(get_string('correct', 'local_aitutor'), 'badge bg-success badge-success')
                : \html_writer::span(get_string('incorrect', 'local_aitutor'), 'badge bg-danger badge-danger');
        }
        return self::status_badge($attempt->status);
    }

    /**
     * Mastery before and after an answer as bars: the part kept, then the gain (green) or the loss (red).
     *
     * @param \stdClass $attempt
     * @return string HTML, empty when the service returned no mastery
     */
    public static function mastery_change_html(\stdClass $attempt): string {
        $before = self::decode($attempt->masterybefore ?? null);
        $after = self::decode($attempt->masteryafter ?? null);
        $html = '';
        foreach ($after as $skill => $value) {
            $new = max(0.0, min(1.0, (float)$value));
            $old = array_key_exists($skill, $before) ? max(0.0, min(1.0, (float)$before[$skill])) : $new;
            $kept = (int)round(100 * min($old, $new));
            $change = (int)round(100 * abs($new - $old));
            $bars = \html_writer::div('', 'progress-bar bg-primary', ['style' => "width: {$kept}%"]);
            if ($change > 0) {
                $bars .= \html_writer::div('', 'progress-bar ' . ($new >= $old ? 'bg-success' : 'bg-danger'),
                    ['style' => "width: {$change}%"]);
            }
            $delta = $new - $old;
            $text = format_float($old, 2) . ' → ' . format_float($new, 2);
            if (abs($delta) >= 0.0005) {
                $text .= ' ' . \html_writer::span(($delta > 0 ? '+' : '−') . format_float(abs($delta), 3),
                    $delta > 0 ? 'text-success' : 'text-danger');
            }
            $label = get_string('masterychange', 'local_aitutor', (object)['skill' => $skill,
                'before' => format_float($old, 2), 'after' => format_float($new, 2)]);
            $html .= \html_writer::div(
                \html_writer::div(\html_writer::tag('strong', s($skill)) . \html_writer::span($text, 'ms-2 ml-2'),
                    'd-flex justify-content-between small mb-1') .
                \html_writer::div($bars, 'progress', ['style' => 'height: 0.75rem', 'role' => 'img',
                    'aria-label' => $label]),
                'mb-2');
        }
        return $html;
    }

    /**
     * Approved tasks of a course a learner has not answered yet (no graded or pending attempt).
     *
     * @param int $courseid
     * @param int $userid
     * @param string $exclude a task id to leave out (the current one)
     * @return \stdClass[] task id => task record, oldest first
     */
    public static function open_tasks(int $courseid, int $userid, string $exclude = ''): array {
        global $DB;
        $rows = $DB->get_records_sql(
            "SELECT t.*
               FROM {local_aitutor_task} t
              WHERE t.courseid = :courseid AND t.status = 'approved' AND t.taskid <> :exclude
                    AND NOT EXISTS (SELECT 1 FROM {local_aitutor_attempt} a
                                     WHERE a.taskid = t.taskid AND a.userid = :userid
                                           AND a.status IN ('graded', 'pending'))
           ORDER BY t.timecreated ASC, t.id ASC",
            ['courseid' => $courseid, 'exclude' => $exclude, 'userid' => $userid]);
        $result = [];
        foreach ($rows as $row) {
            $result[$row->taskid] = $row;
        }
        return $result;
    }

    /**
     * Open tasks in the order returned by the service's active Layer 4 ranker.
     *
     * @param int $courseid
     * @param int $userid
     * @param int $k
     * @param string $exclude a task id to leave out
     * @return array|null list of [task record, ranked row]; null when the service could not rank
     */
    public static function recommended_tasks(int $courseid, int $userid, int $k, string $exclude = ''): ?array {
        $open = self::open_tasks($courseid, $userid, $exclude);
        if (!$open) {
            return [];
        }
        try {
            $client = new client();
            $ranked = $client->rank_tasks($userid, array_keys($open), $k);
        } catch (client_exception $e) {
            debugging('local_aitutor: /tasks/rank failed: ' . $e->getMessage(), DEBUG_DEVELOPER);
            return null;
        }
        $result = [];
        foreach ($ranked as $row) {
            $taskid = (string)($row['task_id'] ?? '');
            if (isset($open[$taskid])) {
                $result[] = [$open[$taskid], $row];
            }
        }
        return $result;
    }

    /**
     * The Socratic dialogue of a learner on a task: the turns of the latest session.
     *
     * @param int $userid
     * @param string $taskid
     * @return array [sessionid or null, turns oldest first, complete]
     */
    public static function tutor_session(int $userid, string $taskid): array {
        global $DB;
        $last = $DB->get_records('local_aitutor_turn', ['userid' => $userid, 'taskid' => $taskid],
            'timecreated DESC, id DESC', '*', 0, 1);
        if (!$last) {
            return [null, [], false];
        }
        $last = reset($last);
        $turns = $DB->get_records('local_aitutor_turn',
            ['userid' => $userid, 'taskid' => $taskid, 'sessionid' => $last->sessionid], 'timecreated ASC, id ASC');
        return [$last->sessionid, array_values($turns), (bool)$last->complete];
    }

    /**
     * Store one turn of a Socratic dialogue.
     *
     * @param int $courseid
     * @param int $userid
     * @param string $taskid
     * @param string $sessionid
     * @param string $role learner or tutor
     * @param string $content
     * @param string|null $status reply status from /tutor
     * @param bool $complete the dialogue ended with this turn
     * @param string|null $clientkey key of the message form
     * @return \stdClass
     */
    public static function add_turn(int $courseid, int $userid, string $taskid, string $sessionid, string $role,
            string $content, ?string $status = null, bool $complete = false, ?string $clientkey = null): \stdClass {
        global $DB;
        $record = (object)[
            'courseid' => $courseid,
            'userid' => $userid,
            'taskid' => $taskid,
            'sessionid' => $sessionid,
            'clientkey' => $clientkey,
            'role' => $role,
            'content' => $content,
            'status' => $status,
            'complete' => (int)$complete,
            'timecreated' => time(),
        ];
        $record->id = $DB->insert_record('local_aitutor_turn', $record);
        return $record;
    }

    /**
     * Text of a /tutor reply, as shown in the dialogue.
     *
     * @param array $reply status, hint, question, message
     * @return string
     */
    public static function tutor_reply_text(array $reply): string {
        $parts = [];
        foreach (['hint', 'question', 'message'] as $key) {
            if (!empty($reply[$key]) && is_string($reply[$key])) {
                $parts[] = trim($reply[$key]);
            }
        }
        return implode("\n\n", array_unique($parts));
    }

    /**
     * Table rows comparing mastery before and after an answer.
     *
     * @param \stdClass $attempt
     * @return \html_table|null
     */
    public static function mastery_table(\stdClass $attempt): ?\html_table {
        $before = self::decode($attempt->masterybefore ?? null);
        $after = self::decode($attempt->masteryafter ?? null);
        if (!$after) {
            return null;
        }
        $table = new \html_table();
        $table->head = [
            get_string('skilltag', 'local_aitutor'),
            get_string('masterybefore', 'local_aitutor'),
            get_string('masteryafter', 'local_aitutor'),
        ];
        foreach ($after as $skill => $value) {
            $old = $before[$skill] ?? null;
            $delta = $old === null ? '' : sprintf(' (%+.3f)', $value - $old);
            $table->data[] = [
                s($skill),
                $old === null ? '-' : format_float($old, 3),
                format_float($value, 3) . $delta,
            ];
        }
        return $table;
    }
}
