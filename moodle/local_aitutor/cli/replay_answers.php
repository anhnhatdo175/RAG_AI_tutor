<?php
// This file is part of the RAG AI tutor project (P3-06).

/**
 * Submit answers as learners, through the same path as the practice page: the attempt row first, then /submit,
 * then the result on the row. The service grades every answer and moves mastery as it does for a real one.
 * Used to give the demo learners a history (moodle/demo_history.py writes the file); which answer each learner
 * gives is the caller's choice. An answer whose key was already sent is skipped, so the file can be replayed.
 *
 * Usage: php local/aitutor/cli/replay_answers.php --file=/tmp/answers.json
 * File:  [{"username": "hs01", "taskid": "bank-...", "answer": "42", "rtms": 30000, "key": "demo-..."}, ...]
 *
 * @package    local_aitutor
 * @license    http://www.gnu.org/copyleft/gpl.html GNU GPL v3 or later
 */

define('CLI_SCRIPT', true);

require(__DIR__ . '/../../../config.php');
require_once($CFG->libdir . '/clilib.php');

use local_aitutor\client;
use local_aitutor\client_exception;
use local_aitutor\store;

[$options, $unrecognized] = cli_get_params(['file' => '', 'help' => false], ['f' => 'file', 'h' => 'help']);
if ($options['help'] || $options['file'] === '') {
    echo "Submit answers as learners through the service, like the practice page.\n\n" .
        "Options:\n  -f, --file  JSON list of {username, taskid, answer, rtms, key}\n";
    exit($options['help'] ? 0 : 1);
}
$rows = json_decode((string)file_get_contents($options['file']), true);
if (!is_array($rows)) {
    cli_error('The file is not a JSON list.');
}

$client = new client();
client::pseudonym('user', 0); // Fails early when the plugin has no pseudonym salt.
$users = [];
[$graded, $correct, $skipped, $failed] = [0, 0, 0, 0];
foreach ($rows as $row) {
    $username = (string)($row['username'] ?? '');
    if (!isset($users[$username])) {
        $users[$username] = $DB->get_record('user', ['username' => $username, 'deleted' => 0,
            'mnethostid' => $CFG->mnet_localhost_id], '*', MUST_EXIST);
    }
    $user = $users[$username];
    $task = $DB->get_record('local_aitutor_task', ['taskid' => (string)($row['taskid'] ?? ''), 'status' => 'approved'],
        '*', MUST_EXIST);
    if (!is_enrolled(context_course::instance($task->courseid), $user, 'local/aitutor:practice')) {
        cli_error("{$username} cannot practise in course {$task->courseid}.");
    }
    $key = (string)($row['key'] ?? ('replay-' . sha1($user->id . ':' . $task->taskid)));
    $attempt = store::record_attempt((int)$task->courseid, (int)$user->id, $task->taskid, $key,
        (string)($row['answer'] ?? ''), (int)($row['rtms'] ?? 0));
    if ($attempt->status !== 'pending') {
        $skipped++;
        continue;
    }
    try {
        $result = $client->submit((int)$user->id, $task->taskid, (string)$attempt->answer, $key, (int)$attempt->rtms);
        store::apply_result($attempt, $result);
        $graded++;
        $correct += empty($result['correct']) ? 0 : 1;
    } catch (client_exception $e) {
        if (!$e->is_retryable()) {
            store::reject_attempt($attempt, $e->getMessage());
        }
        cli_problem("{$username} {$task->taskid}: " . $e->getMessage());
        $failed++;
    }
}
cli_writeln("Graded {$graded} answer(s) ({$correct} correct); {$skipped} already sent; {$failed} failed.");
