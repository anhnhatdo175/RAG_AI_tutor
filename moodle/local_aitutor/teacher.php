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

[$course, $context, $url] = local_aitutor_setup_page($courseid, '/local/aitutor/teacher.php', [],
    'local/aitutor:manage', 'teacherpage');
$listurl = new moodle_url('/local/aitutor/teacher.php', ['courseid' => $course->id] +
    ($filter === 'all' ? [] : ['filter' => $filter]) +
    ($taskpage === 0 ? [] : ['taskpage' => $taskpage]));
$client = local_aitutor_client_or_notify();

// Approve or reject a task.
if (in_array($action, ['approve', 'reject'], true) && $taskid !== '' && $client) {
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
            $remaining = $DB->count_records_select('local_aitutor_task', "courseid = :courseid AND {$notbank}",
                ['courseid' => $course->id] + $notbankparams);
        } else {
            [$statussql, $statusparams] = $DB->get_in_or_equal($statusfilter, SQL_PARAMS_NAMED, 'status');
            $remaining = $DB->count_records_select('local_aitutor_task',
                "courseid = :courseid AND {$notbank} AND status " . $statussql,
                ['courseid' => $course->id] + $notbankparams + $statusparams);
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
if ($action === 'edit' && $taskid !== '') {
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
    ]);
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
    echo $OUTPUT->heading(get_string('edittask', 'local_aitutor'));
    if ($answerrequired) {
        echo $OUTPUT->notification(get_string('review_empty_task', 'local_aitutor'),
            \core\output\notification::NOTIFY_WARNING);
    }
    $editform->display();
    echo $OUTPUT->footer();
    exit;
}

// Generate tasks.
$skills = null;
if ($client) {
    try {
        $skills = $client->skills();
        if (!$skills) {
            \core\notification::warning(get_string('skill_catalog_empty', 'local_aitutor'));
        }
    } catch (client_exception $e) {
        \core\notification::warning(get_string('skill_catalog_unavailable', 'local_aitutor', $e->getMessage()));
    }
}
$generateform = new generate_form(new moodle_url('/local/aitutor/teacher.php'), [
    'showgrade' => !$client || $client->uses_grade(),
    'skills' => $skills,
]);
$generateform->set_data(['courseid' => $course->id, 'filter' => $filter, 'taskpage' => $taskpage]);
if (($data = $generateform->get_data()) && $client) {
    core_php_time_limit::raise(900);
    $skill = trim((string)$data->skilltag);
    $mode = (string)($data->mode ?? 'practice');
    try {
        if ((int)$data->level === generate_form::LEVEL_FROM_CLASS) {
            // Vòng sinh: the service plans from the class's data which learners lack tasks, groups them and
            // generates only where the generator reaches the level; the skill's bank opens the class pool.
            $learners = get_enrolled_users($context, 'local/aitutor:practice', 0, 'u.id', null, 0, 0, true);
            if (!$learners) {
                redirect($listurl, get_string('nolearners', 'local_aitutor'), null,
                    \core\output\notification::NOTIFY_ERROR);
            }
            $result = $client->round((int)$USER->id, (int)$course->id, $skill, array_keys($learners),
                (int)$data->count, $mode);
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
        }
        // A fixed level for the whole class, chosen by the teacher.
        $tasks = $client->generate((int)$USER->id, (int)$course->id, $skill,
            store::difficulty_for_level((int)$data->level), (int)$data->count, trim((string)($data->grade ?? '')),
            $mode);
        $review = 0;
        foreach ($tasks as $task) {
            store::save_task($course->id, $task, $USER->id);
            $review += ($task['status'] ?? '') === 'needs_review' ? 1 : 0;
        }
        $message = get_string('generated', 'local_aitutor', (object)['count' => count($tasks), 'review' => $review]);
        redirect($listurl, $message, null, $review ? \core\output\notification::NOTIFY_WARNING
            : \core\output\notification::NOTIFY_SUCCESS);
    } catch (client_exception $e) {
        \core\notification::error($e->getMessage());
    }
}

echo $OUTPUT->header();
echo $OUTPUT->heading(get_string('teacherpage', 'local_aitutor'));
$generateform->display();

// Generate, approve and reject change the page in place: no reload, the form keeps its values and the
// list keeps its scroll position. /generate blocks until every task is generated (30-60 s each on Kaggle),
// so the button shows a notice and is locked: a second click would generate the whole batch again.
$waitmessage = json_encode(get_string('generating', 'local_aitutor', '{COUNT}'));
$roundmessage = json_encode(get_string('roundrunning', 'local_aitutor'));
$failmessage = json_encode(get_string('softfailed', 'local_aitutor'));
local_aitutor_page_js(<<<JS
var form = document.querySelector('form[data-aitutor="generate"]');
var list = '#aitutor-tasks';
var failed = function() {
    var box = document.querySelector('#user-notifications');
    if (box) {
        box.innerHTML = '<div class="alert alert-danger" role="alert"></div>';
        box.firstChild.textContent = {$failmessage};
    }
};

// Approve and reject: fetch the action link, then take the new list and notification from the page it returns.
document.addEventListener('click', function(e) {
    var link = e.target.closest(list + ' a[href*="action=approve"], ' + list + ' a[href*="action=reject"]');
    if (!link || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey) {
        return;
    }
    e.preventDefault();
    var row = link.closest('tr');
    if (row.dataset.busy) {
        return;
    }
    row.dataset.busy = '1';
    row.style.opacity = '0.5';
    soft.load(link.href).then(function(page) {
        soft.notices(page.doc);
        if (!soft.swap(page.doc, list)) {
            throw new Error('no task list');
        }
    }).catch(function() {
        // Do not follow the link again: the action may already be done. Show the current state instead.
        window.location.reload();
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
    var count = form.querySelector('select[name="count"]');
    var level = form.querySelector('select[name="level"]');
    var box = document.createElement('div');
    box.className = 'alert alert-info d-flex align-items-center mt-3';
    box.setAttribute('role', 'status');
    var spinner = document.createElement('span');
    spinner.className = 'spinner-border spinner-border-sm me-2';
    spinner.setAttribute('aria-hidden', 'true');
    var text = document.createElement('span');
    text.textContent = level && level.value === '0' ? {$roundmessage}
        : {$waitmessage}.replace('{COUNT}', count ? count.value : '1');
    var clock = document.createElement('span');
    clock.className = 'ms-2 text-muted';
    box.append(spinner, text, clock);
    form.appendChild(box);
    soft.buttons(form, true);
    var started = Date.now();
    var timer = setInterval(function() {
        var s = Math.floor((Date.now() - started) / 1000);
        clock.textContent = '(' + Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0') + ')';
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
        soft.swap(page.doc, list);
    }).catch(failed).finally(function() {
        clearInterval(timer);
        box.remove();
        soft.buttons(form, false);
        busy = false;
    });
});
JS
);

// Task list (the JS above swaps #aitutor-tasks after approve, reject and generate).
echo $OUTPUT->heading(get_string('tasklist', 'local_aitutor'), 3);
echo html_writer::start_div('', ['id' => 'aitutor-tasks']);
// The bank exercises of the class pool need no review: the list holds the generated tasks, and one line
// says how many bank exercises the learners also see.
[$notbank, $notbankparams] = store::not_bank_sql();
$statuscounts = $DB->get_records_sql(
    "SELECT status, COUNT(id) AS taskcount FROM {local_aitutor_task}
      WHERE courseid = :courseid AND {$notbank} GROUP BY status",
    ['courseid' => $course->id] + $notbankparams
);
$allcount = array_sum(array_map(static fn($record) => (int)$record->taskcount, $statuscounts));
$bankcount = $DB->count_records_select('local_aitutor_task', 'courseid = :courseid AND ' .
    $DB->sql_like('taskid', ':bankprefix'), ['courseid' => $course->id, 'bankprefix' => store::BANK_PREFIX . '%']);
if ($bankcount) {
    echo html_writer::div(get_string('bankpoolinfo', 'local_aitutor', $bankcount), 'small text-muted mb-2');
}
if (!$allcount) {
    echo $OUTPUT->notification(get_string('notasks', 'local_aitutor'), 'info');
} else {
    // Filter pills with the count of each group; "to review" is what the teacher has to act on.
    $pills = '';
    foreach ($filters as $name => $statuses) {
        $count = $statuses === null ? $allcount : 0;
        if ($statuses !== null) {
            foreach ($statuses as $status) {
                $count += (int)($statuscounts[$status]->taskcount ?? 0);
            }
        }
        $pillurl = new moodle_url('/local/aitutor/teacher.php', ['courseid' => $course->id] +
            ($name === 'all' ? [] : ['filter' => $name]));
        $badge = $name === 'todo' && $count ? 'bg-warning text-dark badge-warning' : 'bg-secondary badge-secondary';
        $label = get_string('filter_' . $name, 'local_aitutor') . ' ' .
            html_writer::span($count, "badge {$badge} ms-1 ml-1");
        $pills .= html_writer::tag('li', html_writer::link($pillurl, $label,
            ['class' => 'nav-link' . ($name === $filter ? ' active' : ''),
                'aria-current' => $name === $filter ? 'page' : null]), ['class' => 'nav-item']);
    }
    echo html_writer::tag('ul', $pills, ['class' => 'nav nav-pills mb-3', 'aria-label' => get_string('filter')]);

    $statuses = $filters[$filter];
    if ($statuses === null) {
        $filteredcount = $allcount;
        $select = "courseid = :courseid AND {$notbank}";
        $params = ['courseid' => $course->id] + $notbankparams;
    } else {
        $statuscondition = $DB->get_in_or_equal($statuses, SQL_PARAMS_NAMED, 'status');
        $select = "courseid = :courseid AND {$notbank} AND status " . $statuscondition[0];
        $params = ['courseid' => $course->id] + $notbankparams + $statuscondition[1];
        $filteredcount = $DB->count_records_select('local_aitutor_task', $select, $params);
    }

    if (!$filteredcount) {
        echo $OUTPUT->notification(get_string('nofiltered', 'local_aitutor'), 'info');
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

        $table = new html_table();
        $table->head = [
            get_string('prompt', 'local_aitutor'),
            get_string('status'),
            get_string('attempts', 'local_aitutor'),
            get_string('actions'),
        ];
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
        $buttons = ['approve' => 'btn-success', 'edit' => 'btn-outline-secondary', 'reject' => 'btn-outline-danger'];
        foreach ($tasks as $task) {
            $actions = [];
            $key = store::prompt_key((string)$task->prompt);
            if (in_array($task->status, ['draft', 'needs_review'], true)) {
                $names = $buttons;
                if ($key === '') {
                    unset($names['approve']);
                }
                foreach ($names as $name => $style) {
                    $params = ['courseid' => $course->id, 'taskid' => $task->taskid, 'action' => $name] +
                        ($filter === 'all' ? [] : ['filter' => $filter]) +
                        ($taskpage === 0 ? [] : ['taskpage' => $taskpage]);
                    if ($name !== 'edit') {
                        $params['sesskey'] = sesskey();
                    }
                    $actions[] = html_writer::link(new moodle_url('/local/aitutor/teacher.php', $params),
                        get_string('review_' . $name, 'local_aitutor'), ['class' => "btn btn-sm {$style} mb-1"]);
                }
            }
            $attempts = $DB->count_records('local_aitutor_attempt', ['taskid' => $task->taskid]);
            $prompt = shorten_text(format_string($task->prompt), 160);
            $meta = store::socratic_badge($task->mode ?? 'practice') . html_writer::span(s($task->skilltag) . ' · ' .
                store::level_label((float)$task->difficulty), 'text-muted');
            $cell = html_writer::div($meta, 'small mb-1') . html_writer::div($prompt);
            if (($task->mode ?? '') === 'socratic' && (string)($task->question ?? '') !== '') {
                $cell .= html_writer::div(get_string('firstquestion', 'local_aitutor') . ': ' .
                    s(shorten_text((string)$task->question, 140)), 'small');
            }
            if ($sources = store::citations_html($task, true)) {
                $cell .= html_writer::div($sources, 'small text-muted mt-1');
            }
            if ($task->status === 'needs_review') {
                $cell .= html_writer::div(get_string('needsreview_help', 'local_aitutor'), 'small text-muted');
            }
            if ($key !== '' && $task->status !== 'rejected' && $promptcount[$key] > 1) {
                $cell .= html_writer::span(get_string('duplicateprompt', 'local_aitutor'),
                    'badge bg-warning text-dark mt-1');
            }
            $table->data[] = [
                $cell,
                store::status_badge($task->status),
                $attempts,
                html_writer::div(implode(' ', $actions), 'd-flex flex-wrap gap-1'),
            ];
        }
        $table->size = ['', '7rem', '5rem', '15rem'];
        echo html_writer::table($table);
        echo $OUTPUT->paging_bar($filteredcount, $taskpage, $perpage, $listurl, 'taskpage');
    }
}
echo html_writer::end_div();

echo $OUTPUT->footer();
