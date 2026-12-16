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
use local_aitutor\skills;
use local_aitutor\store;

$courseid = required_param('courseid', PARAM_INT);
$action = optional_param('action', '', PARAM_ALPHA);
$taskid = optional_param('taskid', '', PARAM_ALPHANUMEXT);
$taskpage = max(0, optional_param('taskpage', 0, PARAM_INT));
$perpage = 10;
// Status filter of the generated tasks; approve and reject come back to the same filter. The "bank" view lists the
// bank exercises of the class pool instead, which need no review but can be hidden from the class.
$filters = ['all' => null, 'todo' => ['draft', 'needs_review'], 'approved' => ['approved'], 'rejected' => ['rejected']];
$filter = optional_param('filter', 'all', PARAM_ALPHA);
if (!array_key_exists($filter, $filters) && $filter !== 'bank') {
    $filter = 'all';
}
// Search and filters (text, skill, mode) on top of the status filter.
$query = local_aitutor_list_query(false);
[$querysql, $queryparams] = local_aitutor_list_sql($query);
// The tasks a view lists, as SQL on {local_aitutor_task}: [sql, params].
$scope = static function(string $view) use ($filters): array {
    global $DB;
    if ($view === 'bank') {
        [$sql, $params] = store::bank_sql();
        return [$sql . ' AND status <> :bankclosed', $params + ['bankclosed' => 'closed']];
    }
    [$sql, $params] = store::not_bank_sql();
    if ($filters[$view] !== null) {
        [$statussql, $statusparams] = $DB->get_in_or_equal($filters[$view], SQL_PARAMS_NAMED, 'status');
        $sql .= ' AND status ' . $statussql;
        $params += $statusparams;
    }
    return [$sql, $params];
};

[$course, $context, $url] = local_aitutor_setup_page($courseid, '/local/aitutor/teacher.php', [],
    'local/aitutor:manage', 'teacherpage');
$listurl = new moodle_url('/local/aitutor/teacher.php', ['courseid' => $course->id] +
    ($filter === 'all' ? [] : ['filter' => $filter]) + $query +
    ($taskpage === 0 ? [] : ['taskpage' => $taskpage]));
$client = local_aitutor_client_or_notify();

$enablegeneration = (bool)get_config('local_aitutor', 'enablegeneration');

// After an action that takes a task out of the current view, stay on a page of the list that still exists.
$clamppage = function() use ($scope, $filter, $querysql, $queryparams, $course, $perpage, &$taskpage, $listurl): void {
    global $DB;
    [$scopesql, $scopeparams] = $scope($filter);
    $remaining = $DB->count_records_select('local_aitutor_task', "courseid = :courseid AND {$scopesql}{$querysql}",
        ['courseid' => $course->id] + $scopeparams + $queryparams);
    $lastpage = max(0, (int)ceil($remaining / $perpage) - 1);
    if ($taskpage > $lastpage) {
        $taskpage = $lastpage;
        $listurl->param('taskpage', $taskpage);
    }
};

// The task an action names; gone (deleted in another tab, say), the list comes back with a word, not a database error.
$findtask = static function(string $taskid) use ($DB, $course, &$listurl): \stdClass {
    $task = $DB->get_record('local_aitutor_task', ['courseid' => $course->id, 'taskid' => $taskid]);
    if (!$task) {
        redirect($listurl, get_string('task_missing', 'local_aitutor'), null, \core\output\notification::NOTIFY_WARNING);
    }
    return $task;
};

// Open or close a bank practice topic for this course.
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

// Delete a generated task that no learner has answered: from the service, then Moodle's copy. A task with answers
// stays (reject it instead); a bank exercise is hidden, not deleted.
if ($enablegeneration && $action === 'delete' && $taskid !== '' && $client) {
    require_sesskey();
    $task = $findtask($taskid);
    if (store::is_bank($task->taskid)) {
        redirect($listurl);
    }
    if (!store::deletable($task->taskid)) {
        redirect($listurl, get_string('delete_answered', 'local_aitutor'), null, \core\output\notification::NOTIFY_ERROR);
    }
    try {
        $client->delete_task($task->taskid);
    } catch (client_exception $e) {
        // 404: the service no longer has it, so only Moodle's copy is left to remove. Any other error keeps both.
        if ($e->httpstatus !== 404) {
            redirect($listurl, $e->getMessage(), null, \core\output\notification::NOTIFY_ERROR);
        }
    }
    $DB->delete_records('local_aitutor_task', ['id' => $task->id]);
    $clamppage();
    redirect($listurl, get_string('review_delete_done', 'local_aitutor'), null, \core\output\notification::NOTIFY_SUCCESS);
}

// Approve or reject a generated task; hide a bank exercise from the class, or show it again.
$reviewactions = $enablegeneration ? ['approve', 'reject', 'hide', 'show'] : ['hide', 'show'];
if (in_array($action, $reviewactions, true) && $taskid !== '' && $client) {
    require_sesskey();
    $task = $findtask($taskid);
    if (in_array($action, ['hide', 'show'], true) !== store::is_bank($task->taskid)) {
        redirect($listurl);
    }
    // A task whose generation failed has no prompt; learners would get an empty task.
    if ($action === 'approve' && store::prompt_key((string)$task->prompt) === '') {
        redirect($listurl, get_string('emptyprompt', 'local_aitutor'), null, \core\output\notification::NOTIFY_ERROR);
    }
    try {
        $reviewed = $client->review($task->taskid, $action);
        store::save_task($course->id, $reviewed, $USER->id);
        $clamppage();
        redirect($listurl, get_string('review_' . $action . '_done', 'local_aitutor'), null,
            \core\output\notification::NOTIFY_SUCCESS);
    } catch (client_exception $e) {
        redirect($listurl, $e->getMessage(), null, \core\output\notification::NOTIFY_ERROR);
    }
}

// Edit a task (review action "edit": it goes back to draft and must be approved again).
if ($enablegeneration && $action === 'edit' && $taskid !== '') {
    $task = $findtask($taskid);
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
        skills::chip((string)$task->skilltag),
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

// Generate tasks: one way, the generation round (vòng sinh). The topics come from the service's corpus only, and only
// those a round serves the whole class on (skills::offered): without them the form is not shown.
$catalog = [];
$topics = [];
if ($client) {
    try {
        $topics = $client->topics();
        $catalog = $enablegeneration ? $client->catalog() : [];
        if (!$topics && (!$enablegeneration || !$catalog)) {
            \core\notification::warning(get_string('skill_catalog_empty', 'local_aitutor'));
        }
    } catch (client_exception $e) {
        \core\notification::warning(get_string('skill_catalog_unavailable', 'local_aitutor', $e->getMessage()));
    }
}
$skills = $enablegeneration ? skills::offered($catalog) : [];
$generateform = new generate_form(new moodle_url('/local/aitutor/teacher.php'), ['catalog' => $catalog]);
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
            $bank += $isbank && ($task['status'] ?? '') === 'approved' ? 1 : 0;   // not the ones the teacher hid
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
$openedcounts = $DB->get_records_sql_menu("SELECT skilltag, COUNT(1) FROM {local_aitutor_task}
    WHERE courseid = :course AND status = 'approved' AND " . $DB->sql_like('taskid', ':bank') . " GROUP BY skilltag",
    ['course' => $course->id, 'bank' => store::BANK_PREFIX . '%']);
$opened = array_keys($openedcounts);
if ($client && ($topics || $opened)) {
    echo html_writer::start_div('aitutor-card mb-3');
    echo ui::head(get_string('topics', 'local_aitutor'), get_string('topics_help', 'local_aitutor'), 'i/competencies');
    if ($opened) {
        $chips = [];
        foreach (skills::options($opened) as $tag => $name) {
            $chips[] = ui::chip(s($name) . ' (' . (int)$openedcounts[$tag] . ')', 'success', 't/check', ['title' => $tag]);
        }
        echo html_writer::div(
            html_writer::span(get_string('openedtopics', 'local_aitutor') . ':', 'aitutor-label') . implode('', $chips),
            'aitutor-chips mb-3');
    }
    foreach (['opentopic' => array_diff($topics, $opened), 'closetopic' => $opened] as $operation => $choices) {
        if (!$choices) {
            continue;
        }
        echo html_writer::start_tag('form', ['method' => 'post', 'action' => (new moodle_url('/local/aitutor/teacher.php'))->out(false),
            'class' => 'd-flex flex-wrap align-items-center gap-2 mb-2']);
        foreach (['courseid' => $course->id, 'action' => $operation, 'sesskey' => sesskey()] as $name => $value) {
            echo html_writer::empty_tag('input', ['type' => 'hidden', 'name' => $name, 'value' => $value]);
        }
        $label = get_string($operation, 'local_aitutor');
        echo html_writer::select(skills::options($choices), 'topic', '', false,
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
        // The catalog did not load, or none of its topics has an exercise the service grades.
        echo html_writer::div(ui::icon('i/warning') . html_writer::span(get_string($catalog ? 'generate_nooffered'
            : 'generate_unavailable', 'local_aitutor')), 'aitutor-note aitutor-note--warning');
    }
    echo html_writer::end_div();
}

// The topic picker: the grouped select of the form becomes a searchable list (diacritics ignored, by name, code or
// area) that says, for each topic, what a round can do with it: the gradable bank exercises, the levels the
// generator reaches, and the tasks the class already has. Only the offered topics are listed (skills::offered).
if ($skills) {
    $pool = $DB->get_records_sql_menu("SELECT skilltag, COUNT(1) FROM {local_aitutor_task}
        WHERE courseid = :courseid AND status = 'approved' GROUP BY skilltag", ['courseid' => $course->id]);
    $pickertopics = [];
    foreach (skills::grouped($skills) as $arealabel => $options) {
        foreach ($options as $tag => $label) {
            $tag = (string)$tag;
            $info = $catalog[$tag] ?? null;
            $meta = [];
            $state = 'unknown';   // an older service sends no catalog: nothing to say
            if ($info !== null) {
                // Offered: bank exercises, and levels unless the service has no measured curve (bank only).
                $meta[] = get_string('topic_bank', 'local_aitutor', $info['bank']);
                $meta[] = $info['levels'] ? get_string('topic_levels', 'local_aitutor', skills::levels_text($info['levels']))
                    : get_string('topic_nolevels', 'local_aitutor');
                $state = $info['levels'] ? 'both' : 'bank';
            }
            $count = (int)($pool[$tag] ?? 0);
            $pickertopics[] = [
                'v' => $tag, 'n' => $label, 'a' => $arealabel, 'h' => skills::haystack($tag), 'ha' => skills::fold($arealabel),
                'm' => $meta,
                'p' => $count ? get_string('topic_pool', 'local_aitutor', $count) : '', 's' => $state,
                'hint' => $state === 'unknown' ? '' : get_string('topic_hint_' . $state, 'local_aitutor'),
            ];
        }
    }
    $flags = JSON_UNESCAPED_UNICODE | JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT;
    $topicsjson = json_encode($pickertopics, $flags);
    $topictext = json_encode([
        'search' => get_string('topic_search', 'local_aitutor'),
        'showall' => get_string('topic_showall', 'local_aitutor'),
        'count' => get_string('topic_count', 'local_aitutor', '{n}'),
        'none' => get_string('topic_none', 'local_aitutor', '{q}'),
    ], $flags);
    local_aitutor_page_js(<<<JS
var select = document.querySelector('form[data-aitutor="generate"] select[data-aitutor-topic]');
if (!select) {
    return;
}
var topics = {$topicsjson};
var text = {$topictext};
var fold = function(value) {
    return String(value).toLowerCase().replace(/đ/g, 'd').normalize('NFD').replace(/[\u0300-\u036f]/g, '')
        .replace(/[\s_:-]+/g, ' ').trim();
};
var make = function(tag, cls, content) {
    var el = document.createElement(tag);
    if (cls) {
        el.className = cls;
    }
    if (content !== undefined) {
        el.textContent = content;
    }
    return el;
};
var byValue = {};
topics.forEach(function(topic, i) {
    byValue[topic.v] = i;
});

// The control: a text box (combobox) over the select, which stays in the form for submit and validation.
var wrap = make('div', 'aitutor-topic');
var control = make('div', 'aitutor-topic__control');
var input = make('input', 'form-control aitutor-topic__input');
input.type = 'text';
input.id = select.id + '_search';
input.setAttribute('role', 'combobox');
input.setAttribute('autocomplete', 'off');
input.setAttribute('spellcheck', 'false');
input.setAttribute('aria-autocomplete', 'list');
input.setAttribute('aria-expanded', 'false');
input.placeholder = text.search;
var toggle = make('button', 'aitutor-topic__toggle');
toggle.type = 'button';
toggle.tabIndex = -1;
toggle.setAttribute('aria-label', text.showall);
toggle.innerHTML = '<span aria-hidden="true"></span>';
control.appendChild(input);
control.appendChild(toggle);
var panel = make('div', 'aitutor-topic__panel');
panel.hidden = true;
var list = make('div', 'aitutor-topic__list');
list.id = select.id + '_listbox';
list.setAttribute('role', 'listbox');
var empty = make('div', 'aitutor-topic__empty');
empty.hidden = true;
panel.appendChild(list);
panel.appendChild(empty);
var info = make('div', 'aitutor-topic__info');
info.id = select.id + '_info';
var status = make('div', 'visually-hidden sr-only');
status.setAttribute('role', 'status');
control.appendChild(panel);   // under the text box, over what follows
wrap.appendChild(control);
wrap.appendChild(info);
wrap.appendChild(status);
select.insertAdjacentElement('afterend', wrap);
input.setAttribute('aria-controls', list.id);
var label = document.getElementById(select.id + '_label');
if (label) {
    label.htmlFor = input.id;
    input.setAttribute('aria-labelledby', label.id);
}
input.setAttribute('aria-describedby', info.id + ' ' + 'id_error_' + select.name);
select.classList.add('aitutor-topic-native');
select.tabIndex = -1;
select.setAttribute('aria-hidden', 'true');
// Moodle focuses the first invalid field when validation fails: the text box stands in for the select.
select.addEventListener('focus', function() {
    input.focus();
});
new MutationObserver(function() {
    var invalid = select.classList.contains('is-invalid');
    input.classList.toggle('is-invalid', invalid);
    input.setAttribute('aria-invalid', invalid ? 'true' : 'false');
}).observe(select, {attributes: true, attributeFilter: ['class']});

var shown = [];   // indexes of the topics listed, in order
var active = -1;  // position in shown
var typed = false;

var optionId = function(i) {
    return select.id + '_opt_' + i;
};
var describe = function(topic, box, withArea) {
    box.textContent = '';
    var meta = (withArea ? [topic.a] : []).concat(topic.m);
    if (meta.length) {
        box.appendChild(make('span', 'aitutor-topic__meta', meta.join(' · ')));
    }
    box.appendChild(make('code', 'aitutor-topic__tag', topic.v));
    if (topic.p) {
        box.appendChild(make('span', 'aitutor-topic__badge', topic.p));
    }
};
var render = function(query) {
    var words = fold(query).split(' ').filter(Boolean);
    var matches = function(topic, area) {
        var haystack = area ? topic.h + ' ' + topic.ha : topic.h;
        return words.every(function(word) {
            return haystack.indexOf(word) !== -1;
        });
    };
    // By name and code first; the area's name only when that finds nothing (as skills::search).
    var byArea = words.length > 0 && !topics.some(function(topic) {
        return matches(topic, false);
    });
    list.textContent = '';
    shown = [];
    var group = null;
    var area = null;
    topics.forEach(function(topic, i) {
        if (words.length && !matches(topic, byArea)) {
            return;
        }
        if (topic.a !== area) {
            area = topic.a;
            group = make('div', 'aitutor-topic__group');
            group.setAttribute('role', 'group');
            var head = make('div', 'aitutor-topic__grouphead', area);
            head.id = select.id + '_group_' + i;
            head.setAttribute('role', 'presentation');
            group.setAttribute('aria-labelledby', head.id);
            group.appendChild(head);
            list.appendChild(group);
        }
        var option = make('div', 'aitutor-topic__option');
        option.id = optionId(i);
        option.dataset.index = i;
        option.setAttribute('role', 'option');
        option.setAttribute('aria-selected', select.value === topic.v ? 'true' : 'false');
        option.appendChild(make('span', 'aitutor-topic__name', topic.n));
        var details = make('span', 'aitutor-topic__details');
        describe(topic, details, false);
        option.appendChild(details);
        group.appendChild(option);
        shown.push(i);
    });
    // The group heads count what they list.
    Array.from(list.querySelectorAll('.aitutor-topic__group')).forEach(function(g) {
        g.querySelector('.aitutor-topic__grouphead').appendChild(
            make('span', 'aitutor-topic__groupcount', String(g.querySelectorAll('[role="option"]').length)));
    });
    empty.hidden = shown.length > 0;
    empty.textContent = shown.length ? '' : text.none.replace('{q}', query.trim());
    status.textContent = shown.length ? text.count.replace('{n}', shown.length) : empty.textContent;
    var current = shown.indexOf(byValue[select.value]);
    setActive(typed || current === -1 ? (shown.length ? 0 : -1) : current);
};
var setActive = function(k) {
    var old = list.querySelector('.is-active');
    if (old) {
        old.classList.remove('is-active');
    }
    active = k >= 0 && k < shown.length ? k : -1;
    if (active === -1) {
        input.removeAttribute('aria-activedescendant');
        return;
    }
    var el = document.getElementById(optionId(shown[active]));
    el.classList.add('is-active');
    input.setAttribute('aria-activedescendant', el.id);
    if (!panel.hidden) {
        el.scrollIntoView({block: 'nearest'});
    }
};
var open = function() {
    if (panel.hidden) {
        panel.hidden = false;
        wrap.classList.add('is-open');
        input.setAttribute('aria-expanded', 'true');
        if (active !== -1) {
            document.getElementById(optionId(shown[active])).scrollIntoView({block: 'nearest'});
        }
    }
};
var close = function() {
    panel.hidden = true;
    wrap.classList.remove('is-open');
    input.setAttribute('aria-expanded', 'false');
};
var showSelected = function() {
    var i = byValue[select.value];
    var topic = i === undefined ? null : topics[i];
    input.value = topic ? topic.n : '';
    typed = false;
    info.textContent = '';
    if (topic) {
        var line = make('div', 'aitutor-topic__chosen');
        describe(topic, line, true);
        info.appendChild(line);
        if (topic.hint) {
            info.appendChild(make('div', 'aitutor-topic__hint', topic.hint));
        }
    }
};
var choose = function(i) {
    var topic = topics[i];
    select.value = topic.v;
    select.dispatchEvent(new Event('change', {bubbles: true}));   // Moodle's validation clears its error
    close();
    showSelected();
};

input.addEventListener('input', function() {
    typed = true;
    render(input.value);
    open();
});
input.addEventListener('click', function() {
    if (panel.hidden) {
        render(typed ? input.value : '');
        open();
    }
});
input.addEventListener('focus', function() {
    input.select();
});
// Keys are taken on window in the capture phase: Boost's aria.js handles every [role=combobox] on document in the
// capture phase, with its own idea of the active option, and would move or "select" a second time (or fail).
window.addEventListener('keydown', function(e) {
    if (e.target !== input || !['ArrowDown', 'ArrowUp', 'PageDown', 'PageUp', 'Enter', 'Escape', 'Tab'].includes(e.key)) {
        return;
    }
    if (e.key !== 'Tab') {
        e.stopPropagation();
    }
    var step = {ArrowDown: 1, ArrowUp: -1, PageDown: 8, PageUp: -8}[e.key];
    if (step) {
        e.preventDefault();
        if (panel.hidden) {
            render(typed ? input.value : '');
            open();
            return;
        }
        var target = Math.max(0, Math.min(shown.length - 1, (active === -1 ? (step > 0 ? -1 : shown.length) : active) + step));
        setActive(target);
    } else if (e.key === 'Enter') {
        // Never submits the form from here: a half-typed topic would start a round.
        e.preventDefault();
        if (!panel.hidden && active !== -1) {
            choose(shown[active]);
        } else if (panel.hidden) {
            render(typed ? input.value : '');
            open();
        }
    } else if (e.key === 'Escape') {
        if (!panel.hidden) {
            e.preventDefault();
            close();
        }
        showSelected();
    } else if (e.key === 'Tab') {
        close();
        showSelected();
    }
}, true);
toggle.addEventListener('mousedown', function(e) {
    e.preventDefault();   // keep the focus in the text box
});
toggle.addEventListener('click', function() {
    if (panel.hidden) {
        typed = false;
        render('');
        open();
        input.focus();
    } else {
        close();
    }
});
list.addEventListener('mousedown', function(e) {
    e.preventDefault();
});
list.addEventListener('click', function(e) {
    e.stopPropagation();   // not to Boost's aria.js, which would mark the option selected its own way
    var option = e.target.closest('[role="option"]');
    if (option) {
        choose(Number(option.dataset.index));
    }
});
list.addEventListener('mousemove', function(e) {
    var option = e.target.closest('[role="option"]');
    if (option) {
        var k = shown.indexOf(Number(option.dataset.index));
        if (k !== active) {
            setActive(k);
        }
    }
});
input.addEventListener('blur', function() {
    setTimeout(function() {
        if (!wrap.contains(document.activeElement)) {
            close();
            showSelected();
        }
    }, 0);
});
showSelected();
JS
    );
}

// Generate, approve and reject change the page in place: no reload, the form keeps its values and the
// list keeps its scroll position. /rounds blocks until every task of the round is generated (30-60 s each),
// so the button shows a notice and is locked: a second click would run the round again.
$roundmessage = json_encode(get_string('roundrunning', 'local_aitutor'));
$failmessage = json_encode(get_string('softfailed', 'local_aitutor'));
$confirms = json_encode([
    'reject' => [get_string('reject_confirm_title', 'local_aitutor'), get_string('reject_confirm', 'local_aitutor'),
        get_string('review_reject', 'local_aitutor')],
    'delete' => [get_string('delete_confirm_title', 'local_aitutor'), get_string('delete_confirm', 'local_aitutor'),
        get_string('review_delete', 'local_aitutor')],
], JSON_UNESCAPED_UNICODE);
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

// Reject and delete ask first: a rejected task cannot be approved again from this page, a deleted one is gone.
var confirms = {$confirms};
var confirmAction = function(link, name) {
    var title = confirms[name][0], question = confirms[name][1], label = confirms[name][2];
    return new Promise(function(resolve, reject) {
        require(['core/notification'], function(Notification) {
            var ask = Notification.deleteCancelPromise || Notification.saveCancelPromise;
            if (!ask) {
                return window.confirm(question) ? resolve() : reject();
            }
            ask(title, question, label, {triggerElement: link}).then(resolve, reject);
            return null;
        });
    });
};

// Approve, reject, hide, show and delete: fetch the action link, then take the new list and notification from the
// page it returns.
document.addEventListener('click', function(e) {
    var link = e.target.closest(['approve', 'reject', 'hide', 'show', 'delete'].map(function(name) {
        return list + ' a[href*="action=' + name + '&"], ' + list + ' a[href$="action=' + name + '"]';
    }).join(', '));
    if (!link || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey) {
        return;
    }
    e.preventDefault();
    var card = link.closest('[data-aitutor-task]');
    if (card.dataset.busy) {
        return;
    }
    var name = (link.href.match(/action=(\w+)/) || [])[1];
    (confirms[name] ? confirmAction(link, name) : Promise.resolve()).then(function() {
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
// Task list. The JS above swaps #aitutor-tasks after generate and #aitutor-tasklist after approve, reject, hide,
// show and delete; the chips, the paging, the search and the filters swap #aitutor-tasklist too (soft.list).
echo html_writer::start_tag('section', ['class' => 'aitutor-section', 'id' => 'aitutor-tasks']);
// The list holds the generated tasks, which the teacher reviews. The bank exercises of the class pool need no
// review: one line says how many the learners also see, and the "bank" view lists them, to hide one from the class.
[$notbank, $notbankparams] = store::not_bank_sql();
[$isbank, $isbankparams] = store::bank_sql();
$taskcount = $DB->count_records_select('local_aitutor_task', "courseid = :courseid AND {$notbank}",
    ['courseid' => $course->id] + $notbankparams);
$bankcount = $DB->count_records_select('local_aitutor_task', "courseid = :courseid AND {$isbank} AND status <> :bankclosed",
    ['courseid' => $course->id, 'bankclosed' => 'closed'] + $isbankparams);
$bankshown = $DB->count_records_select('local_aitutor_task', "courseid = :courseid AND {$isbank} AND status = :shown",
    ['courseid' => $course->id, 'shown' => 'approved'] + $isbankparams);
// The counts of the chips follow the search and filters.
$statuscounts = $DB->get_records_sql(
    "SELECT status, COUNT(id) AS taskcount FROM {local_aitutor_task}
      WHERE courseid = :courseid AND {$notbank}{$querysql} GROUP BY status",
    ['courseid' => $course->id] + $notbankparams + $queryparams
);
$allcount = array_sum(array_map(static fn($record) => (int)$record->taskcount, $statuscounts));
$bankmatch = $DB->count_records_select('local_aitutor_task', "courseid = :courseid AND {$isbank} AND status <> :bankclosed{$querysql}",
    ['courseid' => $course->id, 'bankclosed' => 'closed'] + $isbankparams + $queryparams);
echo ui::head(get_string('tasklist', 'local_aitutor'), '', 'i/competencies');
if ($filter === 'bank') {
    echo html_writer::div(ui::icon('i/info') . html_writer::span(get_string('bankview_help', 'local_aitutor')),
        'aitutor-note mb-3');
} else if ($bankshown) {
    echo html_writer::div(ui::icon('i/info') . html_writer::span(get_string('bankpoolinfo', 'local_aitutor', $bankshown)),
        'aitutor-note mb-3');
}
if (!$taskcount && !$bankcount) {
    echo ui::card(ui::empty_state('i/grading', get_string('empty_teacher_title', 'local_aitutor'),
        get_string('notasks', 'local_aitutor')));
} else {
    [$scopesql, $scopeparams] = $scope($filter === 'bank' ? 'bank' : 'all');
    $skilltags = $DB->get_fieldset_sql("SELECT DISTINCT skilltag FROM {local_aitutor_task}
        WHERE courseid = :courseid AND {$scopesql}", ['courseid' => $course->id] + $scopeparams);
    echo local_aitutor_filter_bar(new moodle_url('/local/aitutor/teacher.php'), $query, $skilltags,
        ['courseid' => $course->id, 'filter' => $filter], false);
    echo html_writer::start_div('aitutor-tasklist', ['id' => 'aitutor-tasklist']);
    // Filter chips with the count of each group; "to review" is what the teacher has to act on.
    $pills = '';
    foreach ($filters + ['bank' => null] as $name => $statuses) {
        $count = $name === 'bank' ? $bankmatch : ($statuses === null ? $allcount : 0);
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

    [$scopesql, $scopeparams] = $scope($filter);
    $select = "courseid = :courseid AND {$scopesql}{$querysql}";
    $params = ['courseid' => $course->id] + $scopeparams + $queryparams;
    $filteredcount = $DB->count_records_select('local_aitutor_task', $select, $params);

    if (!$filteredcount) {
        if ($filter === 'bank' && !$bankcount) {
            $empty = ui::empty_state('i/info', get_string('nobank', 'local_aitutor'));
        } else if ($filter === 'all' && !$taskcount && !$query) {
            $empty = ui::empty_state('i/grading', get_string('empty_teacher_title', 'local_aitutor'),
                get_string('notasks', 'local_aitutor'));
        } else {
            $empty = ui::empty_state('i/filter', get_string($query ? 'nomatch' : 'nofiltered', 'local_aitutor'));
        }
        echo ui::card($empty);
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

        // Same prompt as another task the learners can get: the service can return near copies.
        $promptcount = [];
        $allprompts = $DB->get_records_sql(
            'SELECT id, prompt, status FROM {local_aitutor_task} WHERE courseid = :courseid',
            ['courseid' => $course->id]
        );
        $withdrawn = ['rejected', 'hidden', 'closed'];
        foreach ($allprompts as $task) {
            $key = store::prompt_key((string)$task->prompt);
            if ($key !== '' && !in_array($task->status, $withdrawn, true)) {
                $promptcount[$key] = ($promptcount[$key] ?? 0) + 1;
            }
        }
        // One card per task: chips, the whole prompt (the teacher reviews it), the tutor's first question,
        // the sources, and the review actions while the task waits for review. A bank exercise has one action:
        // hide it from the class, or show it again.
        $buttons = ['approve' => ['filled', 't/check'], 'edit' => ['outlined', 'i/edit'], 'reject' => ['text', 't/block']];
        $bankbuttons = ['hide' => ['text', 't/hide'], 'show' => ['outlined', 't/show']];
        $deletebutton = ['delete' => ['text', 't/delete']];
        $cards = '';
        foreach ($tasks as $task) {
            $actions = [];
            $key = store::prompt_key((string)$task->prompt);
            $banktask = store::is_bank($task->taskid);
            $todo = !$banktask && in_array($task->status, ['draft', 'needs_review'], true);
            $names = [];
            if ($todo) {
                $names = $buttons;
                if ($key === '') {
                    unset($names['approve']);
                }
            } else if ($banktask) {
                $name = $task->status === 'hidden' ? 'show' : 'hide';
                $names = [$name => $bankbuttons[$name]];
            }
            if (!$banktask && store::deletable($task->taskid)) {
                $names += $deletebutton;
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
                    in_array($name, ['reject', 'delete'], true) ? ['class' => 'aitutor-btn-danger'] : []);
            }
            $attempts = $DB->count_records('local_aitutor_attempt', ['taskid' => $task->taskid]);
            $chips = ui::chips([
                $banktask ? store::bank_badge($task->taskid) : '',
                // A bank exercise in use is approved by the service; only its hidden state is news to the teacher.
                !$banktask || $task->status === 'hidden' ? store::status_badge($task->status) : '',
                store::socratic_badge($task->mode ?? 'practice'),
                skills::chip((string)$task->skilltag),
                ui::chip(store::level_label((float)$task->difficulty), 'neutral', 'i/chartbar'),
                $key !== '' && !in_array($task->status, $withdrawn, true) && $promptcount[$key] > 1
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
            $cards .= ui::card($body, 'aitutor-taskcard' . ($todo ? ' is-todo' : '') .
                ($task->status === 'hidden' ? ' is-hidden' : ''), ['data-aitutor-task' => $task->taskid]);
        }
        echo html_writer::div($cards, 'aitutor-taskcards');
        echo $OUTPUT->paging_bar($filteredcount, $taskpage, $perpage, $listurl, 'taskpage');
    }
    echo html_writer::end_div();
}
echo html_writer::end_tag('section');

echo $OUTPUT->footer();
