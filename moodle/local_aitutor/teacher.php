<?php
// This file is part of the RAG AI tutor project (P3-06).

/**
 * Teacher page: generate tasks with constraints, then approve, edit or reject them.
 *
 * @package    local_aitutor
 * @license    http://www.gnu.org/copyleft/gpl.html GNU GPL v3 or later
 */

require(__DIR__ . '/../../config.php');
require_once(__DIR__ . '/lib.php');

use local_aitutor\client_exception;
use local_aitutor\form\edit_form;
use local_aitutor\form\generate_form;
use local_aitutor\output\ui;
use local_aitutor\store;

$courseid = required_param('courseid', PARAM_INT);
$action = optional_param('action', '', PARAM_ALPHA);
$taskid = optional_param('taskid', '', PARAM_ALPHANUMEXT);
$taskpage = max(0, optional_param('taskpage', 0, PARAM_INT));
$perpage = 10;
// Status filter of the task list; approve and reject come back to the same filter.
$filters = ['all' => null, 'todo' => ['draft', 'needs_review'], 'approved' => ['approved'], 'rejected' => ['rejected']];
$filter = optional_param('filter', 'all', PARAM_ALPHA);
if (!array_key_exists($filter, $filters)) {
    $filter = 'all';
}
// Search and filters (text, skill, mode) on top of the status filter.
$query = local_aitutor_list_query(false);
[$querysql, $queryparams] = local_aitutor_list_sql($query);

[$course, $context, $url] = local_aitutor_setup_page($courseid, '/local/aitutor/teacher.php', [],
    'local/aitutor:manage', 'teacherpage');
$listurl = new moodle_url('/local/aitutor/teacher.php', ['courseid' => $course->id] +
    ($filter === 'all' ? [] : ['filter' => $filter]) + $query +
    ($taskpage === 0 ? [] : ['taskpage' => $taskpage]));
$client = local_aitutor_client_or_notify();

$enablegeneration = (bool)get_config('local_aitutor', 'enablegeneration');
if (in_array($action, ['opentopic', 'closetopic'], true) && $client && data_submitted()) {
    require_sesskey();
    $skill = required_param('topic', PARAM_TEXT);
    try {
        $response = $client->topic((int)$USER->id, (int)$course->id, $skill, $action === 'opentopic');
        $transaction = $DB->start_delegated_transaction();
        foreach ($response['tasks'] as $item) {
            store::save_task($course->id, $item, $USER->id);
        }
        foreach ($response['closed_ids'] as $id) {
            $DB->set_field('local_aitutor_task', 'status', 'closed',
                ['courseid' => $course->id, 'taskid' => $id, 'skilltag' => $skill]);
        }
        $transaction->allow_commit();
        redirect($listurl, get_string('topicsaved', 'local_aitutor'), null, \core\output\notification::NOTIFY_SUCCESS);
    } catch (client_exception $e) {
        \core\notification::error($e->getMessage());
    }
}

// Approve or reject a task.
if ($enablegeneration && in_array($action, ['approve', 'reject'], true) && $taskid !== '' && $client) {
    require_sesskey();
    $task = $DB->get_record('local_aitutor_task', ['courseid' => $course->id, 'taskid' => $taskid], '*', MUST_EXIST);
    // A task whose generation failed has no prompt; learners would get an empty task.
    if ($action === 'approve' && store::prompt_key((string)$task->prompt) === '') {
        redirect($listurl, get_string('emptyprompt', 'local_aitutor'), null, \core\output\notification::NOTIFY_ERROR);
    }
    try {
        $reviewed = $client->review($task->taskid, $action);
        store::save_task($course->id, $reviewed, $USER->id);
        $statusfilter = $filters[$filter];
        [$notbank, $notbankparams] = store::not_bank_sql();
        if ($statusfilter === null) {
            $remaining = $DB->count_records_select('local_aitutor_task', "courseid = :courseid AND {$notbank}{$querysql}",
                ['courseid' => $course->id] + $notbankparams + $queryparams);
        } else {
            [$statussql, $statusparams] = $DB->get_in_or_equal($statusfilter, SQL_PARAMS_NAMED, 'status');
            $remaining = $DB->count_records_select('local_aitutor_task',
                "courseid = :courseid AND {$notbank} AND status " . $statussql . $querysql,
                ['courseid' => $course->id] + $notbankparams + $statusparams + $queryparams);
        }
        $lastpage = max(0, (int)ceil($remaining / $perpage) - 1);
        if ($taskpage > $lastpage) {
            $taskpage = $lastpage;
            $listurl->param('taskpage', $taskpage);
        }
        redirect($listurl, get_string('review_' . $action . '_done', 'local_aitutor'), null,
            \core\output\notification::NOTIFY_SUCCESS);
    } catch (client_exception $e) {
        redirect($listurl, $e->getMessage(), null, \core\output\notification::NOTIFY_ERROR);
    }
}

// Edit a task (review action "edit": it goes back to draft and must be approved again).
if ($enablegeneration && $action === 'edit' && $taskid !== '') {
    $task = $DB->get_record('local_aitutor_task', ['courseid' => $course->id, 'taskid' => $taskid], '*', MUST_EXIST);
    if (!$client) {
        redirect($listurl);
    }
    try {
        $answerkey = $client->review_answer_key($task->taskid);
    } catch (client_exception $e) {
        redirect($listurl, $e->getMessage(), null, \core\output\notification::NOTIFY_ERROR);
    }
    $answerrequired = store::prompt_key((string)$task->prompt) === '';
    $editform = new edit_form(new moodle_url('/local/aitutor/teacher.php'), ['answerrequired' => $answerrequired]);
    $editform->set_data([
        'courseid' => $course->id,
        'taskid' => $task->taskid,
        'action' => 'edit',
        'filter' => $filter,
        'taskpage' => $taskpage,
        'prompt' => $task->prompt,
        'hints' => implode("\n", store::decode($task->hints)),
        'reason' => $task->reason,
        'answerkey' => $answerkey ?? '',
    ] + $query);
    if ($editform->is_cancelled()) {
        redirect($listurl);
    }
    if (($data = $editform->get_data()) && $client) {
        $edit = [
            'prompt' => trim($data->prompt),
            'hints' => edit_form::hint_lines((string)$data->hints),
            'personalization_reason' => trim((string)$data->reason),
        ];
        if ((string)$data->answerkey !== '') {
            $edit['answer_key'] = (string)$data->answerkey;
        }
        try {
            $reviewed = $client->review($task->taskid, 'edit', $edit);
            store::save_task($course->id, $reviewed, $USER->id);
            redirect($listurl, get_string('review_edit_done', 'local_aitutor'), null,
                \core\output\notification::NOTIFY_SUCCESS);
        } catch (client_exception $e) {
            \core\notification::error($e->getMessage());
        }
    }
    echo $OUTPUT->header();
    echo ui::page_header($course, $context, 'teacher');
    echo html_writer::div(ui::button($listurl, get_string('backtotasks', 'local_aitutor'), 'text', 't/left'), 'aitutor-back');
    echo html_writer::start_div('aitutor-card aitutor-edit');
    echo ui::head(get_string('edittask', 'local_aitutor'), get_string('edittask_help', 'local_aitutor'), 'i/edit');
    echo ui::chips([store::status_badge((string)$task->status), store::socratic_badge($task->mode ?? 'practice'),
        ui::chip(s($task->skilltag), 'neutral', 'i/competencies'),
        ui::chip(store::level_label((float)$task->difficulty), 'neutral', 'i/chartbar')], 'mb-3');
    if ($answerrequired) {
        echo html_writer::div(ui::icon('i/warning') . html_writer::span(get_string('review_empty_task', 'local_aitutor')),
            'aitutor-note aitutor-note--warning mb-3');
    }
    $editform->display();
    echo html_writer::end_div();
    echo $OUTPUT->footer();
    exit;
}

// Generate tasks: one way, the generation round (vòng sinh). The skills come from the service's corpus only:
// without the catalog nothing can be generated, so the form is not shown.
$skills = [];
$topics = [];
if ($client) {
    try {
        $topics = $client->topics();
        $skills = $enablegeneration ? $client->skills() : [];
        if (!$topics && !$skills) {
            \core\notification::warning(get_string('skill_catalog_empty', 'local_aitutor'));
        }
    } catch (client_exception $e) {
        \core\notification::warning(get_string('skill_catalog_unavailable', 'local_aitutor', $e->getMessage()));
    }
}
$generateform = new generate_form(new moodle_url('/local/aitutor/teacher.php'), ['skills' => $skills]);
$generateform->set_data(['courseid' => $course->id, 'filter' => $filter, 'taskpage' => $taskpage] + $query);
if ($enablegeneration && ($data = $generateform->get_data()) && $client) {
    core_php_time_limit::raise(900);
    try {
        // The service plans from the class's data which learners lack tasks, groups them and generates only
        // where the generator reaches the group's level; the skill's bank opens the class pool.
        $learners = get_enrolled_users($context, 'local/aitutor:practice', 0, 'u.id', null, 0, 0, true);
        if (!$learners) {
            redirect($listurl, get_string('nolearners', 'local_aitutor'), null,
                \core\output\notification::NOTIFY_ERROR);
        }
        $result = $client->round((int)$USER->id, (int)$course->id, trim((string)$data->skilltag),
            array_keys($learners), (int)$data->count, (string)$data->mode);
        $new = 0;
        $review = 0;
        $bank = 0;
        foreach ($result['tasks'] as $task) {
            $isbank = ($task['source'] ?? '') === 'bank';
            $bank += $isbank ? 1 : 0;
            if ($isbank && $DB->record_exists('local_aitutor_task', ['taskid' => (string)$task['task_id']])) {
                continue;
            }
            store::save_task($course->id, $task, $USER->id);
            if (!$isbank) {
                $new++;
                $review += ($task['status'] ?? '') === 'needs_review' ? 1 : 0;
            }
        }
        $message = store::round_summary($result['plan'], $new, $review, $bank);
        redirect($listurl, $message, null, $review ? \core\output\notification::NOTIFY_WARNING
            : \core\output\notification::NOTIFY_SUCCESS);
    } catch (client_exception $e) {
        \core\notification::error($e->getMessage());
    }
}

echo $OUTPUT->header();
echo ui::page_header($course, $context, 'teacher', get_string('subtitle_teacher', 'local_aitutor'));
$opened = $DB->get_fieldset_sql("SELECT DISTINCT skilltag FROM {local_aitutor_task}
    WHERE courseid = :course AND status = 'approved' AND " . $DB->sql_like('taskid', ':bank'),
    ['course' => $course->id, 'bank' => store::BANK_PREFIX . '%']);
if ($client && ($topics || $opened)) {
    echo html_writer::start_div('aitutor-card mb-3');
    echo ui::head(get_string('topics', 'local_aitutor'), get_string('topics_help', 'local_aitutor'), 'i/competencies');
    foreach (['opentopic' => array_diff($topics, $opened), 'closetopic' => $opened] as $operation => $choices) {
        if (!$choices) {
            continue;
        }
        echo html_writer::start_tag('form', ['method' => 'post', 'action' => (new moodle_url('/local/aitutor/teacher.php'))->out(false),
            'class' => 'd-flex flex-wrap align-items-center mb-2']);
        foreach (['courseid' => $course->id, 'action' => $operation, 'sesskey' => sesskey()] as $name => $value) {
            echo html_writer::empty_tag('input', ['type' => 'hidden', 'name' => $name, 'value' => $value]);
        }
        $label = get_string($operation, 'local_aitutor');
        echo html_writer::select(array_combine($choices, $choices), 'topic', '', false,
            ['id' => 'select-' . $operation, 'aria-label' => $label, 'class' => 'form-select w-auto']);
        echo html_writer::tag('button', $label, ['type' => 'submit',
            'class' => $operation === 'opentopic' ? 'btn btn-primary' : 'btn btn-outline-secondary']);
        echo html_writer::end_tag('form');
    }
    echo html_writer::end_div();
}
if ($enablegeneration) {
    // The flow in three steps, then the form.
    $steps = '';
    foreach ([1, 2, 3] as $n) {
        $steps .= html_writer::tag('li', html_writer::span($n, 'aitutor-steps__n') .
            html_writer::span(get_string('step' . $n, 'local_aitutor')));
    }
    echo html_writer::start_div('aitutor-card aitutor-generate');
    echo ui::head(get_string('generateheader', 'local_aitutor'), '', 'i/grading');
    echo html_writer::tag('ol', $steps, ['class' => 'aitutor-steps']);
    if ($skills) {
        $generateform->display();
    } else {
        echo html_writer::div(ui::icon('i/warning') . html_writer::span(get_string('generate_unavailable',
            'local_aitutor')), 'aitutor-note aitutor-note--warning');
    }
    echo html_writer::end_div();
}

// Generate, approve and reject change the page in place: no reload, the form keeps its values and the
// list keeps its scroll position. /rounds blocks until every task of the round is generated (30-60 s each),
// so the button shows a notice and is locked: a second click would run the round again.
$roundmessage = json_encode(get_string('roundrunning', 'local_aitutor'));
$failmessage = json_encode(get_string('softfailed', 'local_aitutor'));
$rejecttitle = json_encode(get_string('reject_confirm_title', 'local_aitutor'));
$rejectquestion = json_encode(get_string('reject_confirm', 'local_aitutor'));
$rejectlabel = json_encode(get_string('review_reject', 'local_aitutor'));
local_aitutor_page_js(<<<JS
var form = document.querySelector('form[data-aitutor="generate"]');
var list = '#aitutor-tasklist';
// Status chips, paging, search and filters: in place.
soft.list(list, 'form[data-aitutor-filterform]');
var failed = function() {
    var box = document.querySelector('#user-notifications');
    if (box) {
        box.innerHTML = '<div class="alert alert-danger" role="alert"></div>';
        box.firstChild.textContent = {$failmessage};
    }
};

// Reject asks first: a rejected task cannot be approved again from this page.
var confirmReject = function(link) {
    return new Promise(function(resolve, reject) {
        require(['core/notification'], function(Notification) {
            var ask = Notification.deleteCancelPromise || Notification.saveCancelPromise;
            if (!ask) {
                return window.confirm({$rejectquestion}) ? resolve() : reject();
            }
            ask({$rejecttitle}, {$rejectquestion}, {$rejectlabel}, {triggerElement: link}).then(resolve, reject);
            return null;
        });
    });
};

// Approve and reject: fetch the action link, then take the new list and notification from the page it returns.
document.addEventListener('click', function(e) {
    var link = e.target.closest(list + ' a[href*="action=approve"], ' + list + ' a[href*="action=reject"]');
    if (!link || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey) {
        return;
    }
    e.preventDefault();
    var card = link.closest('[data-aitutor-task]');
    if (card.dataset.busy) {
        return;
    }
    var rejecting = link.href.indexOf('action=reject') !== -1;
    (rejecting ? confirmReject(link) : Promise.resolve()).then(function() {
        card.dataset.busy = '1';
        card.classList.add('is-busy');
        return soft.load(link.href).then(function(page) {
            soft.notices(page.doc);
            if (!soft.swap(page.doc, list)) {
                throw new Error('no task list');
            }
        }).catch(function() {
            // Do not follow the link again: the action may already be done. Show the current state instead,
            // in place if the list can be loaded, else by loading the page again.
            return soft.load(window.location.href).then(function(page) {
                if (!soft.swap(page.doc, list)) {
                    throw new Error('no task list');
                }
            }).catch(function() {
                window.location.reload();
            });
        });
    }, function() {
        // Cancelled.
        return null;
    });
});

// Generate. Listening on window runs after Moodle's own submit handlers, so a failed client-side
// validation (defaultPrevented) leaves the form alone.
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
    var box = document.createElement('div');
    box.className = 'aitutor-waiting aitutor-waiting--card';
    box.setAttribute('role', 'status');
    box.innerHTML = '<div class="aitutor-progress aitutor-progress--indeterminate" aria-hidden="true">' +
        '<div class="aitutor-progress__bar"></div></div><div class="aitutor-waiting__text"><span></span>' +
        '<span class="aitutor-waiting__clock">0:00</span></div>';
    var text = box.querySelector('.aitutor-waiting__text span');
    text.textContent = {$roundmessage};
    var clock = box.querySelector('.aitutor-waiting__clock');
    form.appendChild(box);
    soft.buttons(form, true);
    var started = Date.now();
    var timer = setInterval(function() {
        var s = Math.floor((Date.now() - started) / 1000);
        clock.textContent = Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');
    }, 1000);
    soft.load(form.action, {method: 'POST', body: data}).then(function(page) {
        var invalid = Array.from(page.doc.querySelectorAll('form[data-aitutor="generate"] [id^="id_error_"]'))
            .some(function(el) {
                return el.textContent.trim() !== '';
            });
        if (invalid) {
            // Refused by the server-side validation, so nothing was generated: show the form with its errors.
            form.submit();
            return;
        }
        soft.notices(page.doc);
        soft.swap(page.doc, '#aitutor-tasks');
    }).catch(failed).finally(function() {
        clearInterval(timer);
        box.remove();
        soft.buttons(form, false);
        busy = false;
    });
});
JS
);

if (!$enablegeneration) {
    echo $OUTPUT->footer();
    exit;
}
// Task list. The JS above swaps #aitutor-tasks after generate and #aitutor-tasklist after approve and reject;
// the status chips, the paging, the search and the filters swap #aitutor-tasklist too (soft.list).
echo html_writer::start_tag('section', ['class' => 'aitutor-section', 'id' => 'aitutor-tasks']);
// The bank exercises of the class pool need no review: the list holds the generated tasks, and one line
// says how many bank exercises the learners also see.
[$notbank, $notbankparams] = store::not_bank_sql();
$taskcount = $DB->count_records_select('local_aitutor_task', "courseid = :courseid AND {$notbank}",
    ['courseid' => $course->id] + $notbankparams);
// The counts of the status chips follow the search and filters.
$statuscounts = $DB->get_records_sql(
    "SELECT status, COUNT(id) AS taskcount FROM {local_aitutor_task}
      WHERE courseid = :courseid AND {$notbank}{$querysql} GROUP BY status",
    ['courseid' => $course->id] + $notbankparams + $queryparams
);
$allcount = array_sum(array_map(static fn($record) => (int)$record->taskcount, $statuscounts));
$bankcount = $DB->count_records_select('local_aitutor_task', "courseid = :courseid AND status = 'approved' AND " .
    $DB->sql_like('taskid', ':bankprefix'), ['courseid' => $course->id, 'bankprefix' => store::BANK_PREFIX . '%']);
echo ui::head(get_string('tasklist', 'local_aitutor'), '', 'i/competencies');
if ($bankcount) {
    echo html_writer::div(ui::icon('i/info') . html_writer::span(get_string('bankpoolinfo', 'local_aitutor', $bankcount)),
        'aitutor-note mb-3');
}
if (!$taskcount) {
    echo ui::card(ui::empty_state('i/grading', get_string('empty_teacher_title', 'local_aitutor'),
        get_string('notasks', 'local_aitutor')));
} else {
    $skilltags = $DB->get_fieldset_sql("SELECT DISTINCT skilltag FROM {local_aitutor_task}
        WHERE courseid = :courseid AND {$notbank}", ['courseid' => $course->id] + $notbankparams);
    echo local_aitutor_filter_bar(new moodle_url('/local/aitutor/teacher.php'), $query, $skilltags,
        ['courseid' => $course->id, 'filter' => $filter], false);
    echo html_writer::start_div('aitutor-tasklist', ['id' => 'aitutor-tasklist']);
    // Filter chips with the count of each group; "to review" is what the teacher has to act on.
    $pills = '';
    foreach ($filters as $name => $statuses) {
        $count = $statuses === null ? $allcount : 0;
        if ($statuses !== null) {
            foreach ($statuses as $status) {
                $count += (int)($statuscounts[$status]->taskcount ?? 0);
            }
        }
        $pillurl = new moodle_url('/local/aitutor/teacher.php', ['courseid' => $course->id] +
            ($name === 'all' ? [] : ['filter' => $name]) + $query);
        $current = $name === $filter;
        $label = ($current ? ui::icon('t/check') : '') . html_writer::span(get_string('filter_' . $name, 'local_aitutor')) .
            html_writer::span($count, 'aitutor-filter__count' . ($name === 'todo' && $count ? ' is-alert' : ''));
        $pills .= html_writer::link($pillurl, $label, ['class' => 'aitutor-filter' . ($current ? ' is-selected' : ''),
            'aria-current' => $current ? 'page' : null]);
    }
    echo html_writer::tag('nav', $pills, ['class' => 'aitutor-filters', 'aria-label' => get_string('filter')]);

    $statuses = $filters[$filter];
    if ($statuses === null) {
        $filteredcount = $allcount;
        $select = "courseid = :courseid AND {$notbank}{$querysql}";
        $params = ['courseid' => $course->id] + $notbankparams + $queryparams;
    } else {
        $statuscondition = $DB->get_in_or_equal($statuses, SQL_PARAMS_NAMED, 'status');
        $select = "courseid = :courseid AND {$notbank} AND status " . $statuscondition[0] . $querysql;
        $params = ['courseid' => $course->id] + $notbankparams + $statuscondition[1] + $queryparams;
        $filteredcount = $DB->count_records_select('local_aitutor_task', $select, $params);
    }

    if (!$filteredcount) {
        echo ui::card(ui::empty_state('i/filter', get_string($query ? 'nomatch' : 'nofiltered', 'local_aitutor')));
    } else {
        $lastpage = max(0, (int)ceil($filteredcount / $perpage) - 1);
        $taskpage = min($taskpage, $lastpage);
        if ($taskpage === 0) {
            $listurl->remove_params('taskpage');
        } else {
            $listurl->param('taskpage', $taskpage);
        }
        $tasks = $DB->get_records_select('local_aitutor_task', $select, $params, 'timecreated DESC, id DESC',
            '*', $taskpage * $perpage, $perpage);
        echo $OUTPUT->paging_bar($filteredcount, $taskpage, $perpage, $listurl, 'taskpage');

        // Same prompt as another task that is not rejected: the service can return near copies.
        $promptcount = [];
        $allprompts = $DB->get_records_sql(
            'SELECT id, prompt, status FROM {local_aitutor_task} WHERE courseid = :courseid',
            ['courseid' => $course->id]
        );
        foreach ($allprompts as $task) {
            $key = store::prompt_key((string)$task->prompt);
            if ($key !== '' && $task->status !== 'rejected') {
                $promptcount[$key] = ($promptcount[$key] ?? 0) + 1;
            }
        }
        // One card per task: chips, the whole prompt (the teacher reviews it), the tutor's first question,
        // the sources, and the review actions while the task waits for review.
        $buttons = ['approve' => ['filled', 't/check'], 'edit' => ['outlined', 'i/edit'], 'reject' => ['text', 't/block']];
        $cards = '';
        foreach ($tasks as $task) {
            $actions = [];
            $key = store::prompt_key((string)$task->prompt);
            $todo = in_array($task->status, ['draft', 'needs_review'], true);
            if ($todo) {
                $names = $buttons;
                if ($key === '') {
                    unset($names['approve']);
                }
                foreach ($names as $name => [$style, $icon]) {
                    $params = ['courseid' => $course->id, 'taskid' => $task->taskid, 'action' => $name] +
                        ($filter === 'all' ? [] : ['filter' => $filter]) + $query +
                        ($taskpage === 0 ? [] : ['taskpage' => $taskpage]);
                    if ($name !== 'edit') {
                        $params['sesskey'] = sesskey();
                    }
                    $actions[] = ui::button(new moodle_url('/local/aitutor/teacher.php', $params),
                        get_string('review_' . $name, 'local_aitutor'), $style, $icon,
                        $name === 'reject' ? ['class' => 'aitutor-btn-danger'] : []);
                }
            }
            $attempts = $DB->count_records('local_aitutor_attempt', ['taskid' => $task->taskid]);
            $chips = ui::chips([
                store::status_badge($task->status),
                store::socratic_badge($task->mode ?? 'practice'),
                ui::chip(s($task->skilltag), 'neutral', 'i/competencies'),
                ui::chip(store::level_label((float)$task->difficulty), 'neutral', 'i/chartbar'),
                $key !== '' && $task->status !== 'rejected' && $promptcount[$key] > 1
                    ? ui::chip(get_string('duplicateprompt', 'local_aitutor'), 'warning', 't/copy') : '',
            ]);
            $body = html_writer::div($chips . html_writer::span(get_string('attempts', 'local_aitutor') . ': ' . $attempts,
                'aitutor-muted text-nowrap'), 'aitutor-taskcard__head');
            if ($key !== '') {
                $body .= html_writer::div(ui::rich((string)$task->prompt), 'aitutor-prompt aitutor-prompt--sm');
            } else if ($task->status === 'draft') {
                // Generation failed: say what to do (a task that needs review gets the longer note below).
                $body .= html_writer::div(ui::icon('i/warning') . html_writer::span(get_string('emptyprompt',
                    'local_aitutor')), 'aitutor-note aitutor-note--warning');
            }
            if (($task->mode ?? '') === 'socratic' && (string)($task->question ?? '') !== '') {
                $body .= html_writer::div(ui::icon('t/message') . html_writer::span(html_writer::tag('strong',
                    get_string('firstquestion', 'local_aitutor') . ': ') . s(shorten_text((string)$task->question, 200))),
                    'aitutor-note');
            }
            if ($sources = store::citations_html($task, true)) {
                $body .= html_writer::div($sources, 'aitutor-taskcard__sources');
            }
            if ($task->status === 'needs_review') {
                $body .= html_writer::div(ui::icon('i/warning') . html_writer::span(get_string('needsreview_help',
                    'local_aitutor')), 'aitutor-note aitutor-note--warning');
            }
            if ($actions) {
                $body .= html_writer::div(implode('', $actions), 'aitutor-actions');
            }
            $cards .= ui::card($body, 'aitutor-taskcard' . ($todo ? ' is-todo' : ''), ['data-aitutor-task' => $task->taskid]);
        }
        echo html_writer::div($cards, 'aitutor-taskcards');
        echo $OUTPUT->paging_bar($filteredcount, $taskpage, $perpage, $listurl, 'taskpage');
    }
    echo html_writer::end_div();
}
echo html_writer::end_tag('section');

echo $OUTPUT->footer();
