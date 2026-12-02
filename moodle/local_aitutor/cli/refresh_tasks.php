<?php
// This file is part of the RAG AI tutor project (P3-06).

/**
 * Refresh the tasks stored in Moodle from the tutoring service (GET /tasks/{id}): status, prompt, hints,
 * mode, first Socratic question and citations. Useful after upgrading the plugin, since tasks saved by
 * an older version have no mode or citation details.
 *
 * Usage: php local/aitutor/cli/refresh_tasks.php [--course=TOAN-DEMO]
 *
 * @package    local_aitutor
 * @license    http://www.gnu.org/copyleft/gpl.html GNU GPL v3 or later
 */

define('CLI_SCRIPT', true);

require(__DIR__ . '/../../../config.php');
require_once($CFG->libdir . '/clilib.php');

[$options, $unrecognized] = cli_get_params(['course' => '', 'help' => false], ['c' => 'course', 'h' => 'help']);
if ($options['help']) {
    echo "Refresh the AI tutor tasks stored in Moodle from the tutoring service.\n\n" .
        "Options:\n  -c, --course  short name of one course (default: every course)\n";
    exit(0);
}

$conditions = [];
if ($options['course'] !== '') {
    $course = $DB->get_record('course', ['shortname' => $options['course']], 'id', MUST_EXIST);
    $conditions['courseid'] = $course->id;
}

$client = new \local_aitutor\client();
$done = 0;
$failed = 0;
foreach ($DB->get_records('local_aitutor_task', $conditions, 'id ASC') as $task) {
    try {
        \local_aitutor\store::save_task((int)$task->courseid, $client->get_task($task->taskid), (int)$task->createdby);
        $done++;
    } catch (\local_aitutor\client_exception $e) {
        cli_problem($task->taskid . ': ' . $e->getMessage());
        $failed++;
    }
}
cli_writeln("Refreshed {$done} task(s); {$failed} failed.");
exit($failed ? 1 : 0);
