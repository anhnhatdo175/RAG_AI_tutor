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
use local_aitutor\output\ui;
use local_aitutor\store;

$courseid = required_param('courseid', PARAM_INT);
$taskid = optional_param('taskid', '', PARAM_ALPHANUMEXT);
$attemptid = optional_param('attempt', 0, PARAM_INT);
$taskpage = max(0, optional_param('taskpage', 0, PARAM_INT));
$perpage = 10;
// Search and filters of the task list (text, skill, mode, the learner's own state); kept while a task is open,
// so "back to the list" comes back to the same list.
$query = local_aitutor_list_query(true);

$params = ($taskid !== '' ? ['taskid' => $taskid] : []) + $query +
    ($taskpage === 0 ? [] : ['taskpage' => $taskpage]);
[$course, $context, $url] = local_aitutor_setup_page($courseid, '/local/aitutor/practice.php', $params,
    'local/aitutor:practice', 'practicepage');

// Task list.
if ($taskid === '') {
    echo $OUTPUT->header();
    echo ui::page_header($course, $context, 'practice', get_string('subtitle_practice', 'local_aitutor'));
    $total = $DB->count_records('local_aitutor_task', ['courseid' => $course->id, 'status' => 'approved']);
    if (!$total) {
        echo ui::card(ui::empty_state('i/edit', get_string('empty_practice_title', 'local_aitutor'),
            get_string('nopractice', 'local_aitutor')));
        echo $OUTPUT->footer();
        exit;
    }
    [$querysql, $queryparams] = local_aitutor_list_sql($query, (int)$USER->id);
    $select = 'courseid = :courseid AND status = :status' . $querysql;
    $selectparams = ['courseid' => $course->id, 'status' => 'approved'] + $queryparams;
    $matched = $query ? $DB->count_records_select('local_aitutor_task', $select, $selectparams) : $total;
    $lastpage = max(0, (int)ceil($matched / $perpage) - 1);
    $taskpage = min($taskpage, $lastpage);
    $listurl = new moodle_url('/local/aitutor/practice.php', ['courseid' => $course->id] + $query);
    if ($taskpage > 0) {
        $listurl->param('taskpage', $taskpage);
    }
    $tasks = $DB->get_records_select('local_aitutor_task', $select, $selectparams, 'timecreated ASC, id ASC', '*',
        $taskpage * $perpage, $perpage);

    // One list item per task: a state icon, the prompt with its chips, the last result and the action.
    $rows = '';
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
        $taskparams = ['courseid' => $course->id, 'taskid' => $task->taskid] + $query +
            ($taskpage === 0 ? [] : ['taskpage' => $taskpage]);
        if ($counted) {
            $link = ui::button(new moodle_url('/local/aitutor/practice.php', $taskparams + ['attempt' => $counted->id]),
                get_string('viewresult', 'local_aitutor'), 'text');
        } else {
            $link = ui::button(new moodle_url('/local/aitutor/practice.php', $taskparams),
                $last ? get_string('tryagain', 'local_aitutor') : get_string('start', 'local_aitutor'),
                $last ? 'outlined' : 'tonal', $last ? 'i/reload' : '');
        }
        if (!$last) {
            [$tone, $icon] = ['neutral', 'i/edit'];
        } else if ($last->status === 'graded') {
            [$tone, $icon] = $last->correct ? ['success', 't/check'] : ['danger', 'i/invalid'];
        } else {
            [$tone, $icon] = ['warning', $last->status === 'rejected' ? 'i/warning' : 'i/duration'];
        }
        $rows .= html_writer::tag('li',
            html_writer::span(ui::icon($icon), "aitutor-list__lead aitutor-list__lead--{$tone}") .
            html_writer::div(
                html_writer::div(ui::preview((string)$task->prompt, 140), 'aitutor-list__title') .
                store::task_chips($task), 'aitutor-list__body') .
            html_writer::div(($last ? store::result_badge($last) : '') . $link, 'aitutor-list__trail'),
            ['class' => 'aitutor-list__item']);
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
    $summary = get_string('progresssummary', 'local_aitutor', (object)['done' => $done, 'total' => $total, 'correct' => $right]);
    echo ui::stats([
        ui::stat((string)$done, get_string('stat_done', 'local_aitutor'), 'i/edit', 'primary', '/ ' . $total,
            ui::progress($done / $total, 'primary', $summary, 'aitutor-stat__progress')),
        ui::stat((string)$right, get_string('stat_correct', 'local_aitutor'), 't/check', 'success'),
        ui::stat($done ? round(100 * $right / $done) . '%' : '–', get_string('stat_accuracy', 'local_aitutor'),
            'i/chartbar', 'info'),
    ]);

    // Recommended next tasks: the open tasks ranked by the service for this learner (Layer 4). The first one is
    // the next step; the others are alternatives.
    $viewid = random_string(32);
    $recommended = store::recommended_tasks((int)$course->id, (int)$USER->id, 3, '', $viewid);
    if ($recommended === null) {
        echo html_writer::div(ui::icon('i/info') . html_writer::span(get_string('norecommendation', 'local_aitutor')),
            'aitutor-note mb-4');
    } else if ($recommended) {
        $cards = '';
        foreach (array_values($recommended) as $i => [$rtask, $ranked]) {
            $start = ui::button(new moodle_url('/local/aitutor/practice.php',
                ['courseid' => $course->id, 'taskid' => $rtask->taskid, 'recview' => $viewid] + $query +
                ($taskpage === 0 ? [] : ['taskpage' => $taskpage])),
                get_string('start', 'local_aitutor'), $i === 0 ? 'filled' : 'tonal', $i === 0 ? 't/right' : '');
            $cards .= ui::card(
                ($i === 0 ? html_writer::div(ui::icon('i/star') . get_string('recommended_top', 'local_aitutor'),
                    'aitutor-overline') : '') .
                store::task_chips($rtask) .
                html_writer::div(ui::preview((string)$rtask->prompt, $i === 0 ? 220 : 120), 'aitutor-rec__title') .
                store::rank_summary($ranked) .
                html_writer::div($start, 'aitutor-actions'),
                'aitutor-rec' . ($i === 0 ? ' aitutor-rec--top aitutor-card--tonal' : ''));
        }
        echo html_writer::tag('section',
            ui::head(get_string('recommended', 'local_aitutor'), get_string('recommended_help', 'local_aitutor'), 'i/star') .
            html_writer::div($cards, 'aitutor-recs'), ['class' => 'aitutor-section']);
    } else {
        // Review never creates a new graded attempt for an already counted task.
        $wrong = $DB->get_records_sql("SELECT a.id, a.taskid, t.prompt
            FROM {local_aitutor_attempt} a JOIN {local_aitutor_task} t
              ON t.taskid = a.taskid AND t.courseid = a.courseid
            WHERE a.courseid = :course AND a.userid = :learner AND t.status = 'approved'
              AND a.status = 'graded' AND a.correct = 0 ORDER BY a.timecreated, a.id",
            ['course' => $course->id, 'learner' => $USER->id], 0, 1);
        if ($wrong) {
            $old = reset($wrong);
            echo ui::card(ui::preview((string)$old->prompt, 140) . ui::button(
                new moodle_url('/local/aitutor/practice.php', ['courseid' => $course->id,
                    'taskid' => $old->taskid, 'attempt' => $old->id]),
                get_string('reviewwrong', 'local_aitutor'), 'tonal'));
        }
    }

    // All tasks, with search and filters. The search, the filters and the paging swap #aitutor-practicelist
    // without a reload (soft.list); without JS the form and the links load the page.
    echo html_writer::start_tag('section', ['class' => 'aitutor-section']);
    echo ui::head(get_string('alltasks', 'local_aitutor'), '', 'i/competencies', ui::chip((string)$total));
    $skilltags = $DB->get_fieldset_sql("SELECT DISTINCT skilltag FROM {local_aitutor_task}
        WHERE courseid = :courseid AND status = 'approved'", ['courseid' => $course->id]);
    echo local_aitutor_filter_bar(new moodle_url('/local/aitutor/practice.php'), $query, $skilltags,
        ['courseid' => $course->id], true);
    echo html_writer::start_div('aitutor-tasklist', ['id' => 'aitutor-practicelist']);
    if ($query) {
        echo html_writer::div(get_string('matchcount', 'local_aitutor', (object)['shown' => $matched, 'total' => $total]),
            'aitutor-muted mb-2', ['role' => 'status']);
    }
    if (!$matched) {
        echo ui::card(ui::empty_state('i/filter', get_string('nomatch', 'local_aitutor')));
    } else {
        echo $OUTPUT->paging_bar($matched, $taskpage, $perpage, $listurl, 'taskpage');
        echo html_writer::tag('ul', $rows, ['class' => 'aitutor-list']);
        echo $OUTPUT->paging_bar($matched, $taskpage, $perpage, $listurl, 'taskpage');
    }
    echo html_writer::end_div();
    echo html_writer::end_tag('section');
    local_aitutor_page_js("soft.list('#aitutor-practicelist', 'form[data-aitutor-filterform]');");
    echo $OUTPUT->footer();
    exit;
}

$task = $DB->get_record('local_aitutor_task',
    ['courseid' => $course->id, 'taskid' => $taskid, 'status' => 'approved']);
if (!$task) {
    // Hidden, rejected or deleted by the teacher since the learner opened it (or never given): back to the list
    // with a word, not a database error. An answer typed into the page is not sent: the task is no longer given.
    redirect(new moodle_url('/local/aitutor/practice.php', ['courseid' => $course->id] + $query +
        ($taskpage === 0 ? [] : ['taskpage' => $taskpage])), get_string('task_gone', 'local_aitutor'), null,
        \core\output\notification::NOTIFY_WARNING);
}
$viewid = optional_param('recview', '', PARAM_ALPHANUM);
if (strlen($viewid) === 32) {
    try {
        (new \local_aitutor\client())->record_choice((int)$USER->id, (int)$course->id, $viewid, $task->taskid);
    } catch (client_exception $e) {
        debugging('Could not record recommendation choice', DEBUG_DEVELOPER);
    }
}
$taskurl = new moodle_url('/local/aitutor/practice.php',
    ['courseid' => $course->id, 'taskid' => $task->taskid] + $query +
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
$isbank = store::is_bank($task->taskid);
if ($isbank || ($task->mode ?? '') === 'socratic') {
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
                $examples = is_array($reply['examples'] ?? null) ? $reply['examples'] : null;
                $source = (string)($reply['source'] ?? '');
                $showvia = $isbank && ($source === 'method_question' || ($source === 'retrieval' && !empty($examples)));
                store::add_turn($course->id, (int)$USER->id, $task->taskid, $sessionid, 'tutor',
                    ($showvia ? get_string('via_' . $source, 'local_aitutor') . ' ' : '') . store::tutor_reply_text($reply),
                    (string)($reply['status'] ?? ''), !empty($reply['complete']), null, $examples);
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
echo ui::page_header($course, $context, 'practice');

$listurl = new moodle_url('/local/aitutor/practice.php', ['courseid' => $course->id] + $query +
    ($taskpage === 0 ? [] : ['taskpage' => $taskpage]));
echo html_writer::div(ui::button($listurl, get_string('backtolist', 'local_aitutor'), 'text', 't/left'), 'aitutor-back');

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
$content = store::task_chips($task) . html_writer::div(ui::rich((string)$task->prompt), 'aitutor-prompt');
// In a Socratic task the tutor gives the hints one at a time; listing them all here would give the steps away.
// The other tasks show their hints one by one too (see the script below); without JS the list shows them all.
$hints = $tutorform ? [] : store::decode($task->hints);
if ($hints) {
    $items = '';
    foreach ($hints as $hint) {
        $items .= html_writer::tag('li', ui::rich((string)$hint));
    }
    $content .= html_writer::tag('details',
        html_writer::tag('summary', ui::icon('i/info') . get_string('showhints', 'local_aitutor') . ' ' .
            ui::chip((string)count($hints))) .
        html_writer::tag('ol', $items),
        ['class' => 'aitutor-hints', 'data-aitutor-hints' => count($hints)]);
}
$why = '';
if ((string)$task->reason !== '') {
    $why .= html_writer::div(s($task->reason), 'mb-2');
}
// Learners see the source and topic of each citation, not the excerpt (see store::citations_html).
$why .= store::citations_html($task, false);
if ($why !== '') {
    $content .= html_writer::tag('details', html_writer::tag('summary', get_string('whythistask', 'local_aitutor')) .
        html_writer::div($why, 'aitutor-details__body'), ['class' => 'aitutor-details']);
}
echo ui::card($content, 'aitutor-task');

$nexthint = json_encode(get_string('hint_next', 'local_aitutor'));
local_aitutor_page_js(<<<JS
// Hints one at a time: opening the list shows the first; a button shows the next.
var hintButton = function(box) {
    var button = box.querySelector('[data-aitutor-hint-next]');
    if (!button) {
        return;
    }
    var total = box.querySelectorAll('li').length;
    var shown = box.querySelectorAll('li:not([hidden])').length;
    if (shown >= total) {
        button.remove();
        return;
    }
    button.textContent = {$nexthint} + ' (' + (shown + 1) + '/' + total + ')';
};
document.addEventListener('click', function(e) {
    var next = e.target.closest('[data-aitutor-hint-next]');
    if (next) {
        var hidden = next.closest('[data-aitutor-hints]').querySelector('li[hidden]');
        if (hidden) {
            hidden.hidden = false;
            hidden.classList.add('is-new');
        }
        hintButton(next.closest('[data-aitutor-hints]'));
        return;
    }
    var summary = e.target.closest('[data-aitutor-hints] > summary');
    var box = summary && summary.parentElement;
    if (!box || box.dataset.ready) {
        return;
    }
    box.dataset.ready = '1';
    var items = box.querySelectorAll('li');
    items.forEach(function(li, i) {
        li.hidden = i > 0;
    });
    if (items.length > 1) {
        var button = document.createElement('button');
        button.type = 'button';
        button.className = 'btn btn-sm aitutor-btn-tonal';
        button.setAttribute('data-aitutor-hint-next', '');
        box.appendChild(button);
        hintButton(box);
    }
});
JS
);

// The Socratic dialogue. It stays visible after the final answer, but read-only.
if ($tutorform) {
    [$sessionid, $turns, $complete] = store::tutor_session((int)$USER->id, $task->taskid);
    // A chat: the tutor on the left with its avatar, the learner on the right.
    $avatar = html_writer::span(ui::icon('i/grading'), 'aitutor-msg__avatar');
    $bubble = function(string $who, string $text, bool $mine, string $status = '', string $extra = '') use ($avatar): string {
        return html_writer::div(
            ($mine ? '' : $avatar) .
            html_writer::div(
                html_writer::div(html_writer::span($who) . $status, 'aitutor-msg__meta') .
                html_writer::div(ui::rich($text), 'aitutor-msg__bubble aitutor-turn') . $extra,
                'aitutor-msg__content'),
            'aitutor-msg' . ($mine ? ' aitutor-msg--mine' : ''));
    };
    $dialogue = '';
    if ($isbank) {
        $dialogue .= $bubble(get_string('tutorname', 'local_aitutor'), get_string('bankquestion', 'local_aitutor'), false);
    }
    if ((string)($task->question ?? '') !== '') {
        $dialogue .= $bubble(get_string('tutorname', 'local_aitutor'), (string)$task->question, false);
    }
    $colours = ['correct' => 'success', 'next_step' => 'primary', 'hint' => 'warning', 'limit_reached' => 'neutral'];
    $icons = ['correct' => 't/check', 'next_step' => 't/right', 'hint' => 'i/info', 'limit_reached' => 'i/duration'];
    foreach ($turns as $turn) {
        if ($turn->role === 'learner') {
            $dialogue .= $bubble(get_string('you', 'local_aitutor'), (string)$turn->content, true);
            continue;
        }
        $status = (string)$turn->status;
        $label = get_string_manager()->string_exists('tutorstatus_' . $status, 'local_aitutor')
            ? get_string('tutorstatus_' . $status, 'local_aitutor') : s($status);
        $exampleshtml = store::tutor_examples_html(store::decode($turn->examples ?? null));
        $dialogue .= $bubble(get_string('tutorname', 'local_aitutor'), (string)$turn->content, false,
            ui::chip($label, $colours[$status] ?? 'neutral', $icons[$status] ?? ''), $exampleshtml);
    }
    $answered = store::counted_attempt((int)$USER->id, $task->taskid);
    if ($isbank) {
        echo html_writer::start_tag('details', $turns ? ['open' => 'open'] : []);
        echo html_writer::tag('summary', get_string('askhelp', 'local_aitutor'), ['class' => 'btn btn-outline-primary mb-2']);
    }
    echo html_writer::start_div('aitutor-card aitutor-tutor', ['id' => 'aitutor-tutor']);
    echo ui::head(get_string('tutorpanel', 'local_aitutor'), get_string('tutorpanel_help', 'local_aitutor'), 't/message');
    echo html_writer::div($dialogue, 'aitutor-chat', ['role' => 'log', 'aria-live' => 'polite',
        'aria-label' => get_string('tutorpanel', 'local_aitutor')]);
    // "Submit your final answer below" only while there is still a final answer to give.
    if ($complete && !$answered) {
        echo html_writer::div(ui::icon('i/info') . html_writer::span(get_string('tutordone', 'local_aitutor')),
            'aitutor-note aitutor-note--info mt-3');
    }
    if (!$answered) {
        $tutorform->set_data(['courseid' => $course->id, 'taskid' => $task->taskid, 'clientkey' => random_string(32),
            'message' => '']);
        echo html_writer::start_div('aitutor-composer');
        $tutorform->display();
        echo html_writer::end_div();
    }
    echo html_writer::end_div();

    if ($isbank) {
        echo html_writer::end_tag('details');
    }
    // Send a message in place: the learner's message shows at once with a typing indicator, and the dialogue
    // panel is swapped without a reload. Enter sends, Shift+Enter starts a new line. On any failure the form is
    // posted normally; its client key makes the service call happen once.
    $sendingmessage = json_encode(get_string('tutorsending', 'local_aitutor'));
    local_aitutor_page_js(<<<JS
var busy = false;
var chatEnd = function() {
    var chat = document.querySelector('#aitutor-tutor .aitutor-chat');
    if (chat) {
        chat.scrollTop = chat.scrollHeight;
    }
};
chatEnd();
document.addEventListener('keydown', function(e) {
    var box = e.target;
    if (!box.matches || !box.matches('form[data-aitutor="tutor"] textarea') || e.key !== 'Enter' || e.shiftKey ||
            e.isComposing || e.keyCode === 229) {
        return;
    }
    e.preventDefault();
    if (box.value.trim() === '') {
        return;
    }
    var send = box.form.querySelector('[type="submit"]');
    if (send) {
        send.click();
    }
});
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
    var box = form.querySelector('textarea');
    var chat = document.querySelector('#aitutor-tutor .aitutor-chat');
    if (chat && box) {
        var mine = document.createElement('div');
        mine.className = 'aitutor-msg aitutor-msg--mine is-pending';
        var bubble = document.createElement('div');
        bubble.className = 'aitutor-msg__bubble';
        bubble.textContent = box.value.trim();
        mine.appendChild(bubble);
        var typing = document.createElement('div');
        typing.className = 'aitutor-msg';
        var avatar = chat.querySelector('.aitutor-msg__avatar');
        if (avatar) {
            typing.appendChild(avatar.cloneNode(true));
        }
        var dots = document.createElement('div');
        dots.className = 'aitutor-msg__bubble aitutor-typing';
        dots.setAttribute('role', 'status');
        dots.innerHTML = '<span></span><span></span><span></span><span class="visually-hidden sr-only"></span>';
        dots.lastChild.textContent = {$sendingmessage};
        typing.appendChild(dots);
        chat.append(mine, typing);
        box.value = '';
        box.readOnly = true;
        chatEnd();
    }
    soft.load(form.action, {method: 'POST', body: data}).then(function(page) {
        if (!soft.swap(page.doc, '#aitutor-tutor')) {
            throw new Error('no dialogue');
        }
        soft.notices(page.doc);
        chatEnd();
        var input = document.querySelector('#aitutor-tutor textarea');
        if (input) {
            input.focus();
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
    echo html_writer::start_div('aitutor-card aitutor-answer');
    if ($tutorform) {
        // Two answer boxes on one page: say which one is graded.
        echo ui::head(get_string('finalanswer', 'local_aitutor'), get_string('finalanswer_help', 'local_aitutor'),
            'i/grades');
    }
    $form->display();
    echo html_writer::end_div();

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
    note.className = 'aitutor-waiting';
    note.setAttribute('role', 'status');
    note.innerHTML = '<div class="aitutor-progress aitutor-progress--indeterminate" aria-hidden="true">' +
        '<div class="aitutor-progress__bar"></div></div><span></span>';
    note.lastChild.textContent = {$gradingmessage};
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
        var result = document.getElementById('aitutor-result');
        if (result) {
            var still = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
            result.scrollIntoView({behavior: still ? 'auto' : 'smooth', block: 'start'});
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

// Result: a state icon and title, the answer, the feedback and the change of mastery.
$correct = $attempt->status === 'graded' && $attempt->correct;
if ($attempt->status === 'graded') {
    [$tone, $icon, $title] = $correct
        ? ['success', 't/check', get_string('correct_title', 'local_aitutor')]
        : ['danger', 'i/invalid', get_string('incorrect_title', 'local_aitutor')];
    $info = '';
} else {
    [$tone, $icon] = $attempt->status === 'rejected' ? ['danger', 'i/warning'] : ['warning', 'i/duration'];
    $title = get_string_manager()->string_exists('status_' . $attempt->status, 'local_aitutor')
        ? get_string('status_' . $attempt->status, 'local_aitutor') : s($attempt->status);
    $info = html_writer::div(get_string('statusinfo_' . $attempt->status, 'local_aitutor'), 'aitutor-muted');
    if ($attempt->status === 'rejected' && (string)$attempt->error !== '') {
        $info .= html_writer::div(s($attempt->error), 'text-danger small');
    }
}
$body = html_writer::tag('h3', $title, ['class' => 'aitutor-result__title']) .
    html_writer::div(get_string('youranswer', 'local_aitutor') . ': ' .
        html_writer::span(s($attempt->answer), 'aitutor-answer-value'), 'aitutor-result__answer') . $info;
if ((string)$attempt->feedback !== '') {
    $body .= html_writer::div(ui::rich((string)$attempt->feedback), 'aitutor-result__feedback');
}
$box = html_writer::div(html_writer::span(ui::icon($icon), 'aitutor-result__icon') . html_writer::div($body,
    'aitutor-result__body'), "aitutor-result aitutor-result--{$tone}", ['role' => 'status']);
if ($mastery = store::mastery_change_html($attempt)) {
    $box .= html_writer::div(html_writer::tag('h4', get_string('newmastery', 'local_aitutor'), ['class' => 'aitutor-label']) .
        $mastery, 'aitutor-result__mastery');
}
echo ui::card($box, 'aitutor-result-card', ['id' => 'aitutor-result']);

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
        ['courseid' => $course->id, 'taskid' => $next->taskid] + $query +
        ($taskpage === 0 ? [] : ['taskpage' => $taskpage]));
    $buttons[] = ui::button($nexturl, get_string('nexttask', 'local_aitutor'), 'filled', 't/right');
}
if (!$counted) {
    $buttons[] = ui::button($taskurl, get_string('tryagain', 'local_aitutor'), $next ? 'outlined' : 'filled', 'i/reload');
}
$buttons[] = ui::button($listurl, get_string('backtolist', 'local_aitutor'), 'text');
$actions = html_writer::div(implode('', $buttons), 'aitutor-actions');
if (!$next) {
    echo ui::card(ui::empty_state('i/star', get_string('nonexttask', 'local_aitutor'), '', $actions));
} else {
    echo ui::card(
        html_writer::div(ui::icon('i/star') . get_string('nextwhy', 'local_aitutor'), 'aitutor-overline') .
        store::task_chips($next) .
        html_writer::div(ui::preview((string)$next->prompt, 160), 'aitutor-rec__title') .
        $nextreason . $actions, 'aitutor-card--tonal aitutor-next');
}
echo $OUTPUT->footer();
