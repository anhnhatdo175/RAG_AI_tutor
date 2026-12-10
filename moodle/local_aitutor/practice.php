<?php
// This file is part of the RAG AI tutor project (P3-06).

/**
 * Learner page: list approved tasks, answer one, see the server-side grade and new mastery.
 *
 * @package    local_aitutor
 * @license    http://www.gnu.org/copyleft/gpl.html GNU GPL v3 or later
 */

require(__DIR__ . '/../../config.php');
require_once(__DIR__ . '/lib.php');

use local_aitutor\client_exception;
use local_aitutor\form\answer_form;
use local_aitutor\form\tutor_form;
use local_aitutor\store;

$courseid = required_param('courseid', PARAM_INT);
$taskid = optional_param('taskid', '', PARAM_ALPHANUMEXT);
$attemptid = optional_param('attempt', 0, PARAM_INT);
$taskpage = max(0, optional_param('taskpage', 0, PARAM_INT));
$perpage = 10;

$params = ($taskid !== '' ? ['taskid' => $taskid] : []) +
    ($taskpage === 0 ? [] : ['taskpage' => $taskpage]);
[$course, $context, $url] = local_aitutor_setup_page($courseid, '/local/aitutor/practice.php', $params,
    'local/aitutor:practice', 'practicepage');

// Task list.
if ($taskid === '') {
    echo $OUTPUT->header();
    echo $OUTPUT->heading(get_string('practicepage', 'local_aitutor'));
    $total = $DB->count_records('local_aitutor_task', ['courseid' => $course->id, 'status' => 'approved']);
    if (!$total) {
        echo $OUTPUT->notification(get_string('nopractice', 'local_aitutor'), 'info');
        echo $OUTPUT->footer();
        exit;
    }
    $lastpage = max(0, (int)ceil($total / $perpage) - 1);
    $taskpage = min($taskpage, $lastpage);
    $listurl = new moodle_url('/local/aitutor/practice.php', ['courseid' => $course->id]);
    if ($taskpage > 0) {
        $listurl->param('taskpage', $taskpage);
    }
    $tasks = $DB->get_records_select('local_aitutor_task', 'courseid = :courseid AND status = :status',
        ['courseid' => $course->id, 'status' => 'approved'], 'timecreated ASC, id ASC', '*',
        $taskpage * $perpage, $perpage);

    $table = new html_table();
    $table->head = [
        get_string('prompt', 'local_aitutor'),
        get_string('skilltag', 'local_aitutor'),
        get_string('level', 'local_aitutor'),
        get_string('lastresult', 'local_aitutor'),
        '',
    ];
    foreach ($tasks as $task) {
        // A graded or pending attempt closes the task (the service takes one answer per task);
        // only a rejected attempt can be answered again.
        $counted = store::counted_attempt((int)$USER->id, $task->taskid);
        $last = $counted;
        if (!$last) {
            $last = $DB->get_records('local_aitutor_attempt', ['userid' => $USER->id, 'taskid' => $task->taskid],
                'timecreated DESC, id DESC', '*', 0, 1);
            $last = $last ? reset($last) : null;
        }
        $result = store::result_badge($last);
        $taskparams = ['courseid' => $course->id, 'taskid' => $task->taskid] +
            ($taskpage === 0 ? [] : ['taskpage' => $taskpage]);
        if ($counted) {
            $link = html_writer::link(new moodle_url('/local/aitutor/practice.php', $taskparams + ['attempt' => $counted->id]),
                get_string('viewresult', 'local_aitutor'), ['class' => 'btn btn-outline-secondary btn-sm text-nowrap']);
        } else {
            $link = html_writer::link(new moodle_url('/local/aitutor/practice.php', $taskparams),
                $last ? get_string('tryagain', 'local_aitutor') : get_string('start', 'local_aitutor'),
                ['class' => 'btn btn-primary btn-sm text-nowrap']);
        }
        $table->data[] = [
            store::bank_badge($task->taskid) . store::socratic_badge($task->mode ?? 'practice') .
                shorten_text(format_string($task->prompt), 120),
            html_writer::span(s($task->skilltag), 'text-nowrap'),
            html_writer::span(store::level_label((float)$task->difficulty), 'text-nowrap'),
            html_writer::span($result, 'text-nowrap'),
            $link,
        ];
    }

    // Keep progress over the whole course, not only the tasks on this page.
    $done = $DB->count_records_sql(
        "SELECT COUNT(DISTINCT a.taskid)
           FROM {local_aitutor_attempt} a
           JOIN {local_aitutor_task} t ON t.taskid = a.taskid AND t.courseid = a.courseid
          WHERE a.courseid = :courseid AND a.userid = :userid AND t.status = 'approved'
            AND a.status IN ('graded', 'pending')",
        ['courseid' => $course->id, 'userid' => $USER->id]
    );
    $right = $DB->count_records_sql(
        "SELECT COUNT(DISTINCT a.taskid)
           FROM {local_aitutor_attempt} a
           JOIN {local_aitutor_task} t ON t.taskid = a.taskid AND t.courseid = a.courseid
          WHERE a.courseid = :courseid AND a.userid = :userid AND t.status = 'approved'
            AND a.status = 'graded' AND a.correct = 1",
        ['courseid' => $course->id, 'userid' => $USER->id]
    );
    $pct = (int)round(100 * $done / $total);
    echo html_writer::div(
        html_writer::div(get_string('progresssummary', 'local_aitutor',
            (object)['done' => $done, 'total' => $total, 'correct' => $right]), 'mb-1') .
        html_writer::div(html_writer::div('', 'progress-bar bg-success', ['style' => "width: {$pct}%"]), 'progress',
            ['style' => 'height: 0.5rem', 'role' => 'progressbar', 'aria-valuenow' => $pct, 'aria-valuemin' => 0,
                'aria-valuemax' => 100, 'aria-label' => get_string('progress')]),
        'mb-3');

    // Recommended next tasks: the open tasks ranked by the service for this learner (Layer 4).
    $recommended = store::recommended_tasks((int)$course->id, (int)$USER->id, 3);
    if ($recommended === null) {
        echo html_writer::div(get_string('norecommendation', 'local_aitutor'), 'small text-muted mb-3');
    } else if ($recommended) {
        $items = '';
        foreach ($recommended as [$rtask, $ranked]) {
            $start = html_writer::link(new moodle_url('/local/aitutor/practice.php',
                ['courseid' => $course->id, 'taskid' => $rtask->taskid] +
                ($taskpage === 0 ? [] : ['taskpage' => $taskpage])),
                get_string('start', 'local_aitutor'), ['class' => 'btn btn-primary btn-sm']);
            $items .= html_writer::tag('li',
                html_writer::div(
                    html_writer::div(store::bank_badge($rtask->taskid) . store::socratic_badge($rtask->mode ?? 'practice') .
                        html_writer::tag('strong', s(shorten_text(format_string($rtask->prompt), 110))), 'me-3 mr-3') .
                    $start, 'd-flex justify-content-between align-items-start') .
                html_writer::div(store::rank_summary($ranked), 'small mt-1'),
                ['class' => 'list-group-item']);
        }
        echo $OUTPUT->box(html_writer::tag('h4', get_string('recommended', 'local_aitutor')) .
            html_writer::div(get_string('recommended_help', 'local_aitutor'), 'small text-muted mb-2') .
            html_writer::tag('ul', $items, ['class' => 'list-group']),
            'generalbox p-3 mb-3');
    }

    echo $OUTPUT->heading(get_string('alltasks', 'local_aitutor'), 4);
    echo $OUTPUT->paging_bar($total, $taskpage, $perpage, $listurl, 'taskpage');
    echo html_writer::table($table);
    echo $OUTPUT->paging_bar($total, $taskpage, $perpage, $listurl, 'taskpage');
    echo $OUTPUT->footer();
    exit;
}

$task = $DB->get_record('local_aitutor_task',
    ['courseid' => $course->id, 'taskid' => $taskid, 'status' => 'approved'], '*', MUST_EXIST);
$taskurl = new moodle_url('/local/aitutor/practice.php',
    ['courseid' => $course->id, 'taskid' => $task->taskid] +
    ($taskpage === 0 ? [] : ['taskpage' => $taskpage]));

$form = new answer_form($taskurl);
if ($data = $form->get_data()) {
    $key = 'practice-' . $USER->id . '-' . $data->attemptkey;
    $rtms = $data->starttime > 0 ? max(0, (time() - (int)$data->starttime) * 1000) : 0;
    $attempt = store::record_attempt($course->id, (int)$USER->id, $task->taskid, $key,
        (string)$data->answer, $rtms);
    if ($attempt->status === 'pending') {
        try {
            $client = new \local_aitutor\client();
            $result = $client->submit((int)$USER->id, $task->taskid, (string)$attempt->answer, $key, (int)$attempt->rtms);
            store::apply_result($attempt, $result);
        } catch (client_exception $e) {
            if ($e->is_retryable()) {
                // Kept as pending; the scheduled task sends it to /sync later.
                \core\notification::warning(get_string('savedforlater', 'local_aitutor'));
            } else {
                store::reject_attempt($attempt, $e->getMessage());
                \core\notification::error($e->getMessage());
            }
        }
    }
    $redirect = new moodle_url($taskurl, ['attempt' => $attempt->id]);
    redirect($redirect);
}

// Socratic tasks: a dialogue with the tutor (POST /tutor) before the final answer. The service grades each
// message and answers with the next question or a hint; it never gives the answer. A finished dialogue
// can be started again with a new session id.
$tutorform = null;
if (($task->mode ?? '') === 'socratic') {
    [$sessionid, $turns, $complete] = store::tutor_session((int)$USER->id, $task->taskid);
    $tutorform = new tutor_form($taskurl, ['restart' => $complete]);
    if ($tutordata = $tutorform->get_data()) {
        $clientkey = (string)$tutordata->clientkey;
        $message = trim((string)$tutordata->message);
        // The same form sent twice (double click, reload) is applied once.
        if (!$DB->record_exists('local_aitutor_turn', ['userid' => $USER->id, 'clientkey' => $clientkey])) {
            if ($sessionid === null || $complete) {
                $sessionid = random_string(32);
            }
            try {
                $client = new \local_aitutor\client();
                $reply = $client->tutor((int)$USER->id, $task->taskid, $sessionid, $message);
                store::add_turn($course->id, (int)$USER->id, $task->taskid, $sessionid, 'learner', $message,
                    null, false, $clientkey);
                store::add_turn($course->id, (int)$USER->id, $task->taskid, $sessionid, 'tutor',
                    store::tutor_reply_text($reply), (string)($reply['status'] ?? ''), !empty($reply['complete']));
            } catch (client_exception $e) {
                \core\notification::error(get_string('tutorfailed', 'local_aitutor', $e->getMessage()));
            }
        }
        $back = new moodle_url($taskurl);
        $back->set_anchor('aitutor-tutor');
        redirect($back);
    }
}

echo $OUTPUT->header();
echo $OUTPUT->heading(get_string('practicepage', 'local_aitutor'));

// The answer just submitted (after the redirect). When it is shown, the page is a result page:
// the task stays visible read-only, the answer form is hidden, and the learner picks what to do next.
$attempt = null;
if ($attemptid) {
    $attempt = $DB->get_record('local_aitutor_attempt', ['id' => $attemptid, 'userid' => $USER->id,
        'taskid' => $task->taskid]) ?: null;
}
// The service takes one answer per learner and task, so a task already answered shows its result
// instead of a form whose answer would be refused.
$counted = store::counted_attempt((int)$USER->id, $task->taskid);
if (!$attempt && $counted) {
    $attempt = $counted;
}

// The task.
$content = html_writer::div(format_text($task->prompt, FORMAT_MARKDOWN), 'aitutor-prompt');
// In a Socratic task the tutor gives the hints one at a time; listing them all here would give the steps away.
$hints = ($task->mode ?? '') === 'socratic' ? [] : store::decode($task->hints);
if ($hints) {
    $items = '';
    foreach ($hints as $hint) {
        $items .= html_writer::tag('li', format_text((string)$hint, FORMAT_MARKDOWN));
    }
    $content .= html_writer::tag('details',
        html_writer::tag('summary', get_string('showhints', 'local_aitutor')) . html_writer::tag('ol', $items),
        ['class' => 'mt-2']);
}
$why = '';
if ((string)$task->reason !== '') {
    $why .= html_writer::div(get_string('reason', 'local_aitutor') . ': ' . s($task->reason));
}
// Learners see the source and topic of each citation, not the excerpt (see store::citations_html).
$why .= store::citations_html($task, false);
if ($why !== '') {
    $content .= html_writer::div($why, 'small text-muted mt-2');
}
$meta = store::socratic_badge($task->mode ?? 'practice') . html_writer::span(s($task->skilltag) . ' · ' .
    store::level_label((float)$task->difficulty), 'text-muted small');
echo $OUTPUT->box(html_writer::div($meta, 'mb-2') . $content, 'generalbox p-3 mb-3');

$listurl = new moodle_url('/local/aitutor/practice.php', ['courseid' => $course->id] +
    ($taskpage === 0 ? [] : ['taskpage' => $taskpage]));

// The Socratic dialogue. It stays visible after the final answer, but read-only.
if ($tutorform) {
    [$sessionid, $turns, $complete] = store::tutor_session((int)$USER->id, $task->taskid);
    // A chat: the tutor on the left, the learner on the right.
    $bubble = function(string $who, string $text, bool $mine): string {
        $style = 'max-width: 85%;' . ($mine ? ' margin-left: auto;' : '');
        return html_writer::div(html_writer::div($who, 'small fw-bold font-weight-bold mb-1') .
            html_writer::div(format_text($text, FORMAT_MARKDOWN), 'aitutor-turn'),
            'p-2 mb-2 rounded border ' . ($mine ? 'border-primary' : 'bg-light'), ['style' => $style]);
    };
    $dialogue = '';
    if ((string)($task->question ?? '') !== '') {
        $dialogue .= $bubble(get_string('tutorname', 'local_aitutor'), (string)$task->question, false);
    }
    foreach ($turns as $turn) {
        if ($turn->role === 'learner') {
            $dialogue .= $bubble(get_string('you', 'local_aitutor'), (string)$turn->content, true);
            continue;
        }
        $status = (string)$turn->status;
        $label = get_string_manager()->string_exists('tutorstatus_' . $status, 'local_aitutor')
            ? get_string('tutorstatus_' . $status, 'local_aitutor') : s($status);
        $colours = ['correct' => 'success', 'next_step' => 'primary', 'hint' => 'warning', 'limit_reached' => 'secondary'];
        $badge = store::badge($label, $colours[$status] ?? 'secondary', 'ms-1 ml-1');
        $dialogue .= $bubble(get_string('tutorname', 'local_aitutor') . ' ' . $badge, (string)$turn->content, false);
    }
    $panel = html_writer::tag('h4', get_string('tutorpanel', 'local_aitutor')) .
        html_writer::div(get_string('tutorpanel_help', 'local_aitutor'), 'small text-muted mb-2') . $dialogue;
    $answered = store::counted_attempt((int)$USER->id, $task->taskid);
    // "Submit your final answer below" only while there is still a final answer to give.
    if ($complete && !$answered) {
        $panel .= html_writer::div(get_string('tutordone', 'local_aitutor'), 'alert alert-info py-2');
    }
    echo html_writer::start_div('generalbox box p-3 mb-3', ['id' => 'aitutor-tutor']);
    echo $panel;
    if (!$answered) {
        $tutorform->set_data(['courseid' => $course->id, 'taskid' => $task->taskid, 'clientkey' => random_string(32),
            'message' => '']);
        $tutorform->display();
    }
    echo html_writer::end_div();

    // Send a message in place: the dialogue panel is swapped without a reload. On any failure the form is
    // posted normally; its client key makes the service call happen once.
    $sendingmessage = json_encode(get_string('tutorsending', 'local_aitutor'));
    local_aitutor_page_js(<<<JS
var busy = false;
window.addEventListener('submit', function(e) {
    var form = e.target;
    if (!form || !form.matches || !form.matches('form[data-aitutor="tutor"]')) {
        return;
    }
    if (busy || e.defaultPrevented) {
        if (busy) {
            e.preventDefault();
        }
        return;
    }
    e.preventDefault();
    busy = true;
    var data = soft.formData(form, e.submitter);
    soft.buttons(form, true);
    var note = document.createElement('div');
    note.className = 'mt-2 text-muted';
    note.setAttribute('role', 'status');
    note.innerHTML = '<span class="spinner-border spinner-border-sm me-2" aria-hidden="true"></span>';
    note.append({$sendingmessage});
    form.appendChild(note);
    soft.load(form.action, {method: 'POST', body: data}).then(function(page) {
        if (!soft.swap(page.doc, '#aitutor-tutor')) {
            throw new Error('no dialogue');
        }
        soft.notices(page.doc);
        var box = document.querySelector('#aitutor-tutor textarea');
        if (box) {
            box.focus();
        }
        busy = false;
    }).catch(function() {
        form.submit();
    });
});
JS
    );
}

if (!$attempt) {
    $form->set_data([
        'courseid' => $course->id,
        'taskid' => $task->taskid,
        'attemptkey' => random_string(24),
        'starttime' => time(),
    ]);
    if (($task->mode ?? '') === 'socratic') {
        // Two answer boxes on one page: say which one is graded.
        echo html_writer::tag('h4', get_string('finalanswer', 'local_aitutor'));
        echo html_writer::div(get_string('finalanswer_help', 'local_aitutor'), 'small text-muted mb-2');
    }
    $form->display();
    echo html_writer::div(html_writer::link($listurl, get_string('backtolist', 'local_aitutor')), 'mt-3');

    // Submit in place: the result replaces the main region without a reload, and the address becomes the
    // result page. If anything fails the form is posted normally; the attempt key is the same, so the
    // service returns the stored result instead of grading twice.
    $gradingmessage = json_encode(get_string('grading', 'local_aitutor'));
    local_aitutor_page_js(<<<JS
var form = document.querySelector('form[data-aitutor="answer"]');
var busy = false;
window.addEventListener('submit', function(e) {
    if (!form || e.target !== form) {
        return;
    }
    if (busy || e.defaultPrevented) {
        if (busy) {
            e.preventDefault();
        }
        return;
    }
    e.preventDefault();
    busy = true;
    var data = soft.formData(form, e.submitter);
    soft.buttons(form, true);
    var note = document.createElement('div');
    note.className = 'mt-2 text-muted';
    note.setAttribute('role', 'status');
    note.innerHTML = '<span class="spinner-border spinner-border-sm me-2" aria-hidden="true"></span>';
    note.append({$gradingmessage});
    form.appendChild(note);
    soft.load(form.action, {method: 'POST', body: data}).then(function(page) {
        if (!soft.swap(page.doc, '[role="main"]')) {
            throw new Error('no main region');
        }
        soft.notices(page.doc);
        document.title = page.doc.title;
        if (page.redirected) {
            history.replaceState(null, '', page.url);
        }
    }).catch(function() {
        form.submit();
    });
});
JS
    );
    echo $OUTPUT->footer();
    exit;
}

// Result.
$box = html_writer::tag('h4', get_string('result', 'local_aitutor'));
$box .= html_writer::div(get_string('youranswer', 'local_aitutor') . ': ' . html_writer::tag('strong', s($attempt->answer)));
$correct = $attempt->status === 'graded' && $attempt->correct;
if ($attempt->status === 'graded') {
    $type = $correct ? 'success' : 'danger';
    $label = $correct ? get_string('correct', 'local_aitutor') : get_string('incorrect', 'local_aitutor');
    $box .= html_writer::div($label, "alert alert-{$type} mt-2", ['role' => 'status']);
} else {
    $box .= html_writer::div(store::status_badge($attempt->status), 'mt-2');
    $box .= html_writer::div(get_string('statusinfo_' . $attempt->status, 'local_aitutor'), 'small text-muted');
    if ($attempt->status === 'rejected' && (string)$attempt->error !== '') {
        $box .= html_writer::div(s($attempt->error), 'small text-danger');
    }
}
if ((string)$attempt->feedback !== '') {
    $box .= html_writer::div(format_text($attempt->feedback, FORMAT_MARKDOWN), 'mt-2');
}
if ($mastery = store::mastery_change_html($attempt)) {
    $box .= html_writer::tag('h5', get_string('newmastery', 'local_aitutor'), ['class' => 'mt-3']);
    $box .= $mastery;
}
echo $OUTPUT->box($box, 'generalbox p-3 mb-3');

// What next: among the approved tasks this learner has not answered (no graded or pending attempt; a
// rejected one does not count), the one the active service ranker puts first for the new mastery.
// When the service cannot rank them, the oldest one.
$nextreason = '';
$recommended = store::recommended_tasks((int)$course->id, (int)$USER->id, 1, $task->taskid);
if ($recommended) {
    [$next, $ranked] = $recommended[0];
    $nextreason = store::rank_summary($ranked);
} else {
    $open = store::open_tasks((int)$course->id, (int)$USER->id, $task->taskid);
    $next = $open ? reset($open) : null;
}

// Answering again is only possible when nothing was applied yet (the attempt was rejected).
$buttons = [];
if ($next) {
    $nexturl = new moodle_url('/local/aitutor/practice.php',
        ['courseid' => $course->id, 'taskid' => $next->taskid] +
        ($taskpage === 0 ? [] : ['taskpage' => $taskpage]));
    $buttons[] = html_writer::link($nexturl, get_string('nexttask', 'local_aitutor'), ['class' => 'btn btn-primary']);
}
if (!$counted) {
    $buttons[] = html_writer::link($taskurl, get_string('tryagain', 'local_aitutor'),
        ['class' => 'btn ' . ($next ? 'btn-secondary' : 'btn-primary')]);
}
$buttons[] = html_writer::link($listurl, get_string('backtolist', 'local_aitutor'), ['class' => 'btn btn-link']);
if (!$next) {
    echo html_writer::div(get_string('nonexttask', 'local_aitutor'), 'text-muted mb-2');
} else if ($nextreason !== '') {
    echo html_writer::div(
        html_writer::div(get_string('nextwhy', 'local_aitutor') . ' ' . store::socratic_badge($next->mode ?? 'practice') .
            html_writer::tag('strong', s(shorten_text(format_string($next->prompt), 110)))) .
        html_writer::div($nextreason, 'small mt-1'),
        'border rounded p-2 mb-2');
}
echo html_writer::div(implode(' ', $buttons), 'd-flex flex-wrap gap-2');
echo $OUTPUT->footer();
