<?php
// This file is part of the RAG AI tutor project (P3-06).

/**
 * Competence profile from GET /profile: learners see their own, teachers pick a learner.
 *
 * @package    local_aitutor
 * @license    http://www.gnu.org/copyleft/gpl.html GNU GPL v3 or later
 */

require(__DIR__ . '/../../config.php');
require_once(__DIR__ . '/lib.php');

use local_aitutor\client_exception;
use local_aitutor\output\ui;
use local_aitutor\skills;
use local_aitutor\store;

$courseid = required_param('courseid', PARAM_INT);
$userid = optional_param('userid', 0, PARAM_INT);

$course = get_course($courseid);
require_login($course);
$context = context_course::instance($course->id);
$canmanage = has_capability('local/aitutor:manage', $context);
if (!$canmanage) {
    require_capability('local/aitutor:practice', $context);
    $userid = (int)$USER->id;
}

[$course, $context, $url] = local_aitutor_setup_page($courseid, '/local/aitutor/profile.php',
    $userid ? ['userid' => $userid] : [], $canmanage ? 'local/aitutor:manage' : 'local/aitutor:practice',
    'profilepage');

echo $OUTPUT->header();
// A teacher viewing one learner gets no "you" line: the learner's name heads the page instead.
$subtitle = $canmanage ? ($userid ? '' : get_string('subtitle_class', 'local_aitutor'))
    : get_string('subtitle_profile', 'local_aitutor');
echo ui::page_header($course, $context, 'profile', $subtitle);

// The legend of the mastery colours, shared by the class overview and the skill list.
$legend = ui::chips([
    ui::chip(get_string('band_low', 'local_aitutor') . ' (&lt; ' . format_float(0.4, 1) . ')', 'danger'),
    ui::chip(get_string('band_mid', 'local_aitutor'), 'warning'),
    ui::chip(get_string('band_high', 'local_aitutor') . ' (≥ ' . format_float(0.8, 1) . ')', 'success'),
], 'aitutor-legend');

// Teachers: list the learners of the course.
if (!$userid) {
    $learners = get_enrolled_users($context, 'local/aitutor:practice', 0, 'u.*', 'u.lastname, u.firstname');
    if (!$learners) {
        echo ui::card(ui::empty_state('i/user', get_string('nolearners', 'local_aitutor')));
        echo $OUTPUT->footer();
        exit;
    }
    // Class overview: mastery of every learner on the skills this course has tasks for (POST /profiles).
    $skills = $DB->get_fieldset_sql(
        "SELECT DISTINCT skilltag FROM {local_aitutor_task} WHERE courseid = :courseid AND status <> 'rejected'
       ORDER BY skilltag", ['courseid' => $course->id]);
    $skills = array_map('strval', array_keys(skills::options($skills)));   // columns in the order of the names
    $summaries = [];
    if ($skills && ($client = local_aitutor_client_or_notify())) {
        try {
            $summaries = $client->profiles(array_keys($learners), $skills);
        } catch (client_exception $e) {
            \core\notification::warning(get_string('nooverview', 'local_aitutor', $e->getMessage()));
        }
    }
    $table = new html_table();
    $table->attributes['class'] = 'generaltable aitutor-table aitutor-heatmap';
    $table->head = array_merge([get_string('fullname'), get_string('attempts', 'local_aitutor')],
        // The topic's name (its tag as tooltip), in the order of the names.
        $summaries ? array_map(fn(string $skill): string => html_writer::span(s(skills::label($skill)), '',
            ['title' => $skill]), $skills) : []);
    $sums = array_fill_keys($skills, 0.0);
    foreach ($learners as $learner) {
        // The name opens the learner's profile.
        $row = [
            html_writer::link(new moodle_url($url, ['userid' => $learner->id]),
                $OUTPUT->user_picture($learner, ['size' => 28, 'link' => false, 'alttext' => false]) .
                html_writer::span(fullname($learner)), ['class' => 'aitutor-person']),
            $DB->count_records('local_aitutor_attempt', ['courseid' => $course->id, 'userid' => $learner->id]),
        ];
        if ($summaries) {
            $summary = $summaries[(int)$learner->id] ?? ['mastery' => [], 'attempts_by_skill' => []];
            foreach ($skills as $skill) {
                $value = (float)($summary['mastery'][$skill] ?? 0.5);
                $sums[$skill] += $value;
                $row[] = local_aitutor_mastery_cell($value, (int)($summary['attempts_by_skill'][$skill] ?? 0));
            }
        }
        $table->data[] = $row;
    }
    if ($summaries) {
        $mean = new html_table_row(array_merge([get_string('classmean', 'local_aitutor'), ''],
            array_map(fn($skill) => html_writer::span(format_float($sums[$skill] / count($learners), 2), 'aitutor-heat'),
                $skills)));
        $mean->attributes['class'] = 'aitutor-table__total';
        $table->data[] = $mean;
    }
    $help = $summaries ? get_string('classoverview_help', 'local_aitutor') : '';
    echo ui::card(
        ui::head(get_string('classoverview', 'local_aitutor'), $help, 'i/report',
            ui::chip(get_string('learnercount', 'local_aitutor', count($learners)), 'neutral', 'i/user')) .
        ($summaries ? $legend : '') .
        html_writer::div(html_writer::table($table), 'aitutor-table-wrap'));
    echo $OUTPUT->footer();
    exit;
}

$learner = core_user::get_user($userid, '*', MUST_EXIST);
if ($canmanage && !is_enrolled($context, $learner)) {
    throw new moodle_exception('notenrolled', 'local_aitutor');
}
if ($canmanage) {
    echo html_writer::div(ui::button(new moodle_url('/local/aitutor/profile.php', ['courseid' => $course->id]),
        get_string('backtoclass', 'local_aitutor'), 'text', 't/left'), 'aitutor-back');
    echo html_writer::div($OUTPUT->user_picture($learner, ['size' => 48, 'link' => false, 'alttext' => false]) .
        $OUTPUT->heading(fullname($learner), 3, 'mb-0'), 'aitutor-person aitutor-person--lg');
}

$client = local_aitutor_client_or_notify();
$profile = null;
if ($client) {
    try {
        $profile = $client->profile($userid);
    } catch (client_exception $e) {
        \core\notification::error($e->getMessage());
    }
}

if ($profile) {
    $total = (int)($profile['total_attempts'] ?? 0);
    $mastery = $profile['mastery'] ?? [];
    $counts = $profile['attempts_by_skill'] ?? [];
    // Practised skills first; the full list (unpractised skills at their prior) is collapsed.
    $practised = array_intersect_key($mastery, array_filter($counts));
    $strong = count(array_filter($practised, fn($v) => (float)$v >= 0.8));
    $weak = count(array_filter($practised, fn($v) => (float)$v < 0.4));
    echo ui::stats([
        ui::stat((string)$total, get_string('stat_graded', 'local_aitutor'), 'i/grades', 'primary'),
        ui::stat((string)count($practised), get_string('stat_practised', 'local_aitutor'), 'i/competencies', 'info'),
        ui::stat((string)$strong, get_string('band_high', 'local_aitutor'), 't/award', 'success'),
        ui::stat((string)$weak, get_string('band_low', 'local_aitutor'), 'i/flagged', 'danger'),
    ]);
    if ($total === 0) {
        echo ui::card(ui::empty_state('i/report', get_string('coldstart_title', 'local_aitutor'),
            get_string('coldstart', 'local_aitutor'),
            !$canmanage ? ui::button(new moodle_url('/local/aitutor/practice.php', ['courseid' => $course->id]),
                get_string('startpractice', 'local_aitutor'), 'filled', 't/right') : ''));
    }

    // A row per skill: the name and band, a bar, the attempts behind it.
    $skillrow = function(string $skill, float $value, int $attempts): string {
        [$tone, $band] = ui::mastery_band($value);
        $pct = (int)round(100 * max(0, min(1, $value)));
        return html_writer::tag('li',
            html_writer::div(
                html_writer::div(html_writer::tag('strong', s(skills::label($skill)), ['title' => $skill]) .
                    ($attempts > 0 ? ui::chip(get_string($band, 'local_aitutor'), $tone) : ''), 'aitutor-chips') .
                html_writer::div(html_writer::tag('strong', $pct . '%') . ' · ' .
                    get_string('attemptscount', 'local_aitutor', $attempts), 'aitutor-muted text-nowrap'),
                'aitutor-skill__head') .
            ui::progress($value, $attempts > 0 ? $tone : 'neutral',
                get_string('mastery', 'local_aitutor') . ' ' . s(skills::label($skill)) . ': ' . $pct . '%'),
            ['class' => 'aitutor-skill', 'data-skill' => skills::haystack($skill)]);
    };

    $groups = '';
    foreach (['strong_skills' => ['strongskills', 'success'], 'weak_skills' => ['weakskills', 'danger']] as $key => [$string, $tone]) {
        $list = $profile[$key] ?? [];
        if ($list) {
            $groups .= html_writer::div(html_writer::span(get_string($string, 'local_aitutor'), 'aitutor-label') .
                implode('', array_map(fn($row) => ui::chip(s(skills::label((string)$row['skill_tag'])) . ' · ' .
                    format_float((float)$row['mastery'], 2), $tone, '', ['title' => (string)$row['skill_tag']]), $list)),
                'aitutor-chips mb-2');
        }
    }
    $rows = '';
    foreach ($practised as $skill => $value) {
        $rows .= $skillrow((string)$skill, (float)$value, (int)($counts[$skill] ?? 0));
    }
    if ($rows !== '' || $groups !== '') {
        echo ui::card(ui::head(get_string('practisedskills', 'local_aitutor'), '', 'i/competencies') . $groups .
            ($rows !== '' ? $legend . html_writer::tag('ul', $rows, ['class' => 'aitutor-skills']) : ''));
    }

    // Every skill of the service, with a search box (the list is long: one row per skill of the corpus).
    $all = '';
    foreach (array_keys(skills::options(array_map('strval', array_keys($mastery)))) as $skill) {
        $all .= $skillrow((string)$skill, (float)$mastery[$skill], (int)($counts[$skill] ?? 0));
    }
    if ($all !== '') {
        $search = html_writer::div(
            html_writer::label(get_string('skillsearch', 'local_aitutor'), 'aitutor-skillsearch', false,
                ['class' => 'visually-hidden sr-only']) .
            ui::icon('i/search') .
            html_writer::empty_tag('input', ['type' => 'search', 'id' => 'aitutor-skillsearch',
                'class' => 'form-control', 'placeholder' => get_string('skillsearch', 'local_aitutor'),
                'data-aitutor-skillsearch' => '', 'autocomplete' => 'off']),
            'aitutor-search');
        echo html_writer::tag('details',
            html_writer::tag('summary', get_string('allskills', 'local_aitutor', count($mastery))) .
            html_writer::div($search . html_writer::tag('ul', $all, ['class' => 'aitutor-skills', 'id' => 'aitutor-allskills']),
                'aitutor-details__body'),
            ['class' => 'aitutor-card aitutor-details aitutor-details--card']);
        local_aitutor_page_js(<<<JS
document.addEventListener('input', function(e) {
    if (!e.target.matches('[data-aitutor-skillsearch]')) {
        return;
    }
    // By name, tag or area, diacritics ignored (data-skill is skills::haystack, folded the same way).
    var words = e.target.value.toLowerCase().replace(/đ/g, 'd').normalize('NFD').replace(/[\u0300-\u036f]/g, '')
        .replace(/[\s_:-]+/g, ' ').trim().split(' ').filter(Boolean);
    document.querySelectorAll('#aitutor-allskills > li').forEach(function(li) {
        li.hidden = !words.every(function(word) {
            return li.dataset.skill.indexOf(word) !== -1;
        });
    });
});
JS
        );
    }

    // What the service would give this learner next (Layer 4 ranking of the open tasks).
    $recommended = store::recommended_tasks((int)$course->id, $userid, 3);
    if ($recommended) {
        $items = '';
        foreach ($recommended as $i => [$rtask, $ranked]) {
            $title = html_writer::div(ui::preview((string)$rtask->prompt, 140), 'aitutor-list__title');
            $action = '';
            if (!$canmanage || $userid === (int)$USER->id) {
                $action = ui::button(new moodle_url('/local/aitutor/practice.php',
                    ['courseid' => $course->id, 'taskid' => $rtask->taskid]), get_string('start', 'local_aitutor'), 'tonal');
            }
            // The learner reads the reason in plain words; a teacher also gets Δ and the model terms.
            $why = $canmanage && $userid !== (int)$USER->id ? store::rank_reason($ranked) : store::rank_summary($ranked);
            $items .= html_writer::tag('li',
                html_writer::span((string)($i + 1), 'aitutor-list__lead aitutor-list__lead--primary') .
                html_writer::div(store::task_chips($rtask) . $title . $why, 'aitutor-list__body') .
                ($action !== '' ? html_writer::div($action, 'aitutor-list__trail') : ''),
                ['class' => 'aitutor-list__item']);
        }
        echo html_writer::tag('section', ui::head(get_string('recommendednext', 'local_aitutor'), '', 'i/star') .
            html_writer::tag('ol', $items, ['class' => 'aitutor-list']), ['class' => 'aitutor-section']);
    }
}

// Moodle-side history.
$attempts = $DB->get_records('local_aitutor_attempt', ['courseid' => $course->id, 'userid' => $userid],
    'timecreated DESC, id DESC', '*', 0, 20);
if ($attempts) {
    $table = new html_table();
    $table->attributes['class'] = 'generaltable aitutor-table';
    $table->head = [get_string('date'), get_string('skilltag', 'local_aitutor'), get_string('youranswer', 'local_aitutor'),
        get_string('result', 'local_aitutor')];
    foreach ($attempts as $attempt) {
        $skill = $DB->get_field('local_aitutor_task', 'skilltag', ['taskid' => $attempt->taskid]);
        $table->data[] = [userdate($attempt->timecreated, get_string('strftimedatetimeshort')),
            html_writer::span(s(skills::label((string)$skill)), '', ['title' => (string)$skill]),
            html_writer::span(s(shorten_text((string)$attempt->answer, 60)), 'aitutor-answer-value'),
            store::result_badge($attempt) . (isset($attempt->assisted) && $attempt->status === 'graded'
                ? ui::chip(get_string($attempt->assisted ? 'assisted' : 'independent', 'local_aitutor'), 'neutral') : '')];
    }
    echo ui::card(ui::head(get_string('history', 'local_aitutor'), '', 'i/calendar') .
        html_writer::div(html_writer::table($table), 'aitutor-table-wrap'));
}

echo $OUTPUT->footer();
