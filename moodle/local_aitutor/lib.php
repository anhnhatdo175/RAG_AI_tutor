<?php
// This file is part of the RAG AI tutor project (P3-06).

/**
 * Navigation hooks for local_aitutor.
 *
 * @package    local_aitutor
 * @license    http://www.gnu.org/copyleft/gpl.html GNU GPL v3 or later
 */

defined('MOODLE_INTERNAL') || die();

/**
 * Add the AI tutor pages to the course navigation ("More" menu).
 *
 * @param navigation_node $navigation
 * @param stdClass $course
 * @param context $context
 */
function local_aitutor_extend_navigation_course(navigation_node $navigation, stdClass $course, context $context) {
    if (has_capability('local/aitutor:manage', $context)) {
        $navigation->add(
            get_string('teacherpage', 'local_aitutor'),
            new moodle_url('/local/aitutor/teacher.php', ['courseid' => $course->id]),
            navigation_node::TYPE_CUSTOM,
            null,
            'local_aitutor_teacher',
            new pix_icon('i/settings', '')
        );
    }
    if (has_capability('local/aitutor:practice', $context)) {
        $navigation->add(
            get_string('practicepage', 'local_aitutor'),
            new moodle_url('/local/aitutor/practice.php', ['courseid' => $course->id]),
            navigation_node::TYPE_CUSTOM,
            null,
            'local_aitutor_practice',
            new pix_icon('i/edit', '')
        );
    }
    if (has_any_capability(['local/aitutor:practice', 'local/aitutor:manage'], $context)) {
        $navigation->add(
            get_string('profilepage', 'local_aitutor'),
            new moodle_url('/local/aitutor/profile.php', ['courseid' => $course->id]),
            navigation_node::TYPE_CUSTOM,
            null,
            'local_aitutor_profile',
            new pix_icon('i/report', '')
        );
    }
}

/**
 * Set up a course page of the plugin and check the capability.
 *
 * @param int $courseid
 * @param string $script e.g. /local/aitutor/teacher.php
 * @param array $params extra URL parameters
 * @param string $capability
 * @param string $titlestring language string of the page title
 * @return array [stdClass $course, context_course $context, moodle_url $url]
 */
function local_aitutor_setup_page(int $courseid, string $script, array $params, string $capability,
        string $titlestring): array {
    global $PAGE;
    $course = get_course($courseid);
    require_login($course);
    $context = context_course::instance($course->id);
    require_capability($capability, $context);

    $url = new moodle_url($script, ['courseid' => $course->id] + $params);
    $PAGE->set_url($url);
    $PAGE->set_context($context);
    $PAGE->set_pagelayout('incourse');
    $title = get_string($titlestring, 'local_aitutor');
    $PAGE->set_title($title . ': ' . format_string($course->shortname));
    $PAGE->set_heading(format_string($course->fullname));
    $PAGE->navbar->add($title, new moodle_url($script, ['courseid' => $course->id]));
    // Load the text filters (MathJax) on every page, even one that shows no formula yet: the lists and results that
    // the page swaps in without a reload may hold formulas, and MathJax must be there to typeset them.
    filter_manager::instance()->setup_page_for_filters($PAGE, $context);
    return [$course, $context, $url];
}

/**
 * Service client, or null with an error notification when the plugin is not configured.
 *
 * @return \local_aitutor\client|null
 */
function local_aitutor_client_or_notify(): ?\local_aitutor\client {
    try {
        $client = new \local_aitutor\client();
        \local_aitutor\client::pseudonym('user', 0);
        return $client;
    } catch (\local_aitutor\client_exception $e) {
        \core\notification::error($e->getMessage());
        return null;
    }
}

/**
 * Cell of the class overview: a mastery value coloured like the profile bars, with the attempts behind it.
 *
 * @param float $mastery 0..1
 * @param int $attempts attempts on the skill
 * @return string HTML
 */
function local_aitutor_mastery_cell(float $mastery, int $attempts): string {
    [$tone, $band] = \local_aitutor\output\ui::mastery_band($mastery);
    // An unpractised skill reads the service's starting mastery (the skill prior): shown as an outline.
    $class = $attempts > 0 ? "aitutor-heat aitutor-heat--{$tone}" : 'aitutor-heat aitutor-heat--prior';
    $title = $attempts > 0 ? get_string($band, 'local_aitutor') . ' · ' . get_string('attemptscount', 'local_aitutor', $attempts)
        : get_string('band_prior', 'local_aitutor');
    return html_writer::span(format_float($mastery, 2) .
        ($attempts > 0 ? html_writer::span('×' . $attempts, 'aitutor-heat__count') : ''), $class, ['title' => $title]);
}

/**
 * Add inline JS that changes the page in place instead of reloading it.
 *
 * A Moodle action posts or links, the server answers with a redirect, and the browser loads the whole page
 * again: the page flashes and jumps to the top. The code given here runs with a helper `soft` in scope:
 * soft.load(url, init) fetches a page of the site (redirects followed) and parses it, soft.swap(doc, selector)
 * puts the element of that page in place of ours, soft.notices(doc) shows its notifications.
 * The server side does not change, so every action still works without JS.
 *
 * @param string $code JavaScript
 */
function local_aitutor_page_js(string $code): void {
    global $PAGE;
    $helper = <<<'JS'
var soft = {
    load: function(url, init) {
        return fetch(url, Object.assign({credentials: 'same-origin'}, init || {})).then(function(response) {
            if (!response.ok) {
                throw new Error('HTTP ' + response.status);
            }
            return response.text().then(function(text) {
                return {url: response.url, redirected: response.redirected,
                    doc: new DOMParser().parseFromString(text, 'text/html')};
            });
        });
    },
    swap: function(doc, selector) {
        var fresh = doc.querySelector(selector);
        var old = document.querySelector(selector);
        if (!fresh || !old) {
            return false;
        }
        var node = document.importNode(fresh, true);
        old.replaceWith(node);
        soft.typeset(node);
        return true;
    },
    // Content put in the page by script is not seen by the text filters: tell them, so MathJax typesets the
    // formulas of the new content (otherwise they read as raw TeX until the page is loaded again).
    typeset: function(node) {
        require(['core_filters/events'], function(FilterEvents) {
            FilterEvents.notifyFilterContentUpdated([node]);
        });
    },
    // A list that filters, searches and pages in place. selector names the part that is swapped (the results),
    // form the filter form above it. Links of the results (filter chips, paging) and the form load the new
    // results without a reload; the address follows, so Back and a reload show the same list.
    list: function(selector, form) {
        var seq = 0;
        var timer = null;
        // Whether the search being typed already has its history entry (mode 'search', see below).
        var searching = false;
        var go = function(url, mode) {
            var mine = ++seq;
            if (mode !== 'search') {
                searching = false;
            }
            var box = document.querySelector(selector);
            if (box) {
                box.classList.add('is-loading');
                box.setAttribute('aria-busy', 'true');
            }
            return soft.load(url).then(function(page) {
                if (mine !== seq) {
                    return;
                }
                if (!soft.swap(page.doc, selector)) {
                    throw new Error('no list');
                }
                // The hidden fields of the form (the status chip chosen) follow the new results.
                var fresh = page.doc.querySelector(form);
                var ours = document.querySelector(form);
                if (fresh && ours) {
                    fresh.querySelectorAll('input[type="hidden"]').forEach(function(input) {
                        var field = ours.querySelector('input[type="hidden"][name="' + input.name + '"]');
                        if (field) {
                            field.value = input.value;
                        }
                    });
                    var clear = ours.querySelector('[data-aitutor-clearfilter]');
                    var freshclear = fresh.querySelector('[data-aitutor-clearfilter]');
                    if (clear && freshclear) {
                        clear.hidden = freshclear.hidden;
                    }
                }
                // A search adds one entry when its first results come (an earlier request it replaced never
                // got here), the next results of the same search replace it: Back leaves the whole search.
                if (mode === 'search') {
                    mode = searching ? 'replace' : 'push';
                    searching = true;
                }
                // The same address again (Enter after typing, the current chip) is not a new entry.
                if (mode === 'push' && page.url === window.location.href) {
                    mode = 'replace';
                }
                if (mode === 'push') {
                    history.pushState({aitutorlist: true}, '', page.url);
                } else if (mode === 'replace') {
                    history.replaceState({aitutorlist: true}, '', page.url);
                }
            }).catch(function() {
                if (mine === seq) {
                    window.location.href = url;
                }
            });
        };
        var formUrl = function(f) {
            var url = new URL(f.getAttribute('action'), window.location.href);
            new FormData(f).forEach(function(value, name) {
                if (String(value).trim() !== '') {
                    url.searchParams.set(name, value);
                }
            });
            return url.href;
        };
        document.addEventListener('click', function(e) {
            var link = e.target.closest(selector + ' .aitutor-filter, ' + selector + ' .pagination a[href], ' +
                form + ' [data-aitutor-clearfilter]');
            if (!link || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) {
                return;
            }
            e.preventDefault();
            if (link.matches('[data-aitutor-clearfilter]')) {
                var f = document.querySelector(form);
                f.querySelectorAll('input[type="search"], select').forEach(function(field) {
                    field.value = '';
                });
                go(formUrl(f), 'push');
                return;
            }
            go(link.href, 'push');
        });
        window.addEventListener('submit', function(e) {
            if (!e.target.matches || !e.target.matches(form)) {
                return;
            }
            e.preventDefault();
            clearTimeout(timer);
            go(formUrl(e.target), 'push');
        });
        document.addEventListener('change', function(e) {
            var f = e.target.closest && e.target.closest(form);
            if (f && e.target.matches('select')) {
                clearTimeout(timer);
                go(formUrl(f), 'push');
            }
        });
        // Search as one types; one history entry for the whole search.
        document.addEventListener('input', function(e) {
            var f = e.target.closest && e.target.closest(form);
            if (!f || !e.target.matches('input[type="search"]')) {
                return;
            }
            clearTimeout(timer);
            timer = setTimeout(function() {
                go(formUrl(f), 'search');
            }, 350);
        });
        window.addEventListener('popstate', function() {
            var url = new URL(window.location.href);
            var f = document.querySelector(form);
            if (f) {
                f.querySelectorAll('input[type="search"], select').forEach(function(field) {
                    field.value = url.searchParams.get(field.name) || '';
                });
            }
            go(window.location.href, null);
        });
    },
    // Success and info messages become toasts, so they are seen wherever the page is scrolled to;
    // warnings and errors replace the notifications at the top and the page scrolls there.
    notices: function(doc) {
        var fresh = doc.querySelector('#user-notifications');
        var alerts = fresh ? Array.from(fresh.querySelectorAll('.alert')) : [];
        var calm = alerts.every(function(a) {
            return a.classList.contains('alert-success') || a.classList.contains('alert-info');
        });
        if (alerts.length && calm) {
            var old = document.querySelector('#user-notifications');
            if (old) {
                old.innerHTML = '';
            }
            require(['core/toast'], function(Toast) {
                alerts.forEach(function(a) {
                    var copy = a.cloneNode(true);
                    copy.querySelectorAll('button').forEach(function(b) {
                        b.remove();
                    });
                    Toast.add(copy.textContent.trim(), {type: a.classList.contains('alert-success') ? 'success' : 'info'});
                });
            });
            return;
        }
        soft.swap(doc, '#user-notifications');
        var box = document.querySelector('#user-notifications');
        if (alerts.length && box) {
            box.scrollIntoView({behavior: 'smooth', block: 'center'});
        }
    },
    formData: function(form, submitter) {
        try {
            return new FormData(form, submitter || undefined);
        } catch (e) {
            return new FormData(form);
        }
    },
    buttons: function(form, disabled) {
        form.querySelectorAll('[type="submit"]').forEach(function(button) {
            button.disabled = disabled;
        });
    }
};
JS;
    $PAGE->requires->js_amd_inline("(function() {\n" . $helper . "\n" . $code . "\n})();");
}

/**
 * Search and filters of a task list, as the request gives them. Only the values that filter are kept, so the
 * array can be added to the parameters of a URL as it is.
 *
 * @param bool $learner also read the learner's own state filter (todo, done, correct, incorrect)
 * @return array q (text searched in the prompt, the skill's tag and its name), skill, type (practice or socratic), state
 */
function local_aitutor_list_query(bool $learner): array {
    $query = [
        'q' => trim(optional_param('q', '', PARAM_TEXT)),
        'skill' => trim(optional_param('skill', '', PARAM_TEXT)),
        'type' => optional_param('type', '', PARAM_ALPHA),
        'state' => $learner ? optional_param('state', '', PARAM_ALPHA) : '',
    ];
    if (!in_array($query['type'], ['practice', 'socratic'], true)) {
        $query['type'] = '';
    }
    if (!in_array($query['state'], ['todo', 'done', 'correct', 'incorrect'], true)) {
        $query['state'] = '';
    }
    return array_filter($query, static fn($value) => $value !== '');
}

/**
 * SQL of the search and filters of a task list, to add to a WHERE on {local_aitutor_task}.
 *
 * @param array $query from local_aitutor_list_query()
 * @param int $userid the learner, for the state filter
 * @param string $alias alias of the task table, or empty when the query names the table without one
 * @return array [string " AND ..." or empty, array params]
 */
function local_aitutor_list_sql(array $query, int $userid = 0, string $alias = ''): array {
    global $DB;
    // Columns are qualified: inside the attempt subquery a bare taskid would be the attempt's own.
    $p = ($alias !== '' ? $alias : '{local_aitutor_task}') . '.';
    $where = [];
    $params = [];
    if (isset($query['q'])) {
        $like = '%' . $DB->sql_like_escape($query['q']) . '%';
        $or = [$DB->sql_like($p . 'prompt', ':aitutorq1', false, false),
            $DB->sql_like($p . 'skilltag', ':aitutorq2', false, false)];
        $params += ['aitutorq1' => $like, 'aitutorq2' => $like];
        // The topics whose name matches ("phần trăm", "phan tram" or "percent" find Percent-Of).
        $named = \local_aitutor\skills::search(\local_aitutor\skills::known(), $query['q']);
        if ($named) {
            [$in, $inparams] = $DB->get_in_or_equal($named, SQL_PARAMS_NAMED, 'aitutorskilln');
            $or[] = $p . 'skilltag ' . $in;
            $params += $inparams;
        }
        $where[] = '(' . implode(' OR ', $or) . ')';
    }
    if (isset($query['skill'])) {
        $where[] = "{$p}skilltag = :aitutorskill";
        $params['aitutorskill'] = $query['skill'];
    }
    if (isset($query['type'])) {
        $where[] = "{$p}mode = :aitutormode";
        $params['aitutormode'] = $query['type'];
    }
    if (isset($query['state'])) {
        // The same rule as store::counted_attempt(): a graded or pending answer closes the task.
        $attempt = "SELECT 1 FROM {local_aitutor_attempt} fa WHERE fa.taskid = {$p}taskid AND fa.userid = :aitutoruser";
        $where[] = [
            'todo' => "NOT EXISTS ({$attempt} AND fa.status IN ('graded', 'pending'))",
            'done' => "EXISTS ({$attempt} AND fa.status IN ('graded', 'pending'))",
            'correct' => "EXISTS ({$attempt} AND fa.status = 'graded' AND fa.correct = 1)",
            'incorrect' => "EXISTS ({$attempt} AND fa.status = 'graded' AND fa.correct = 0)",
        ][$query['state']];
        $params['aitutoruser'] = $userid;
    }
    return [$where ? ' AND ' . implode(' AND ', $where) : '', $params];
}

/**
 * The search box and filters above a task list. It is a GET form, so it works without JS; soft.list() makes it
 * filter in place.
 *
 * @param moodle_url $action the list page
 * @param array $query from local_aitutor_list_query()
 * @param string[] $skills skills to offer
 * @param array $hidden more fields to keep (courseid, status filter)
 * @param bool $learner offer the learner's state filter
 * @return string HTML
 */
function local_aitutor_filter_bar(moodle_url $action, array $query, array $skills, array $hidden, bool $learner): string {
    $id = 'aitutor-q-' . ($learner ? 'learner' : 'teacher');
    $fields = '';
    foreach ($hidden as $name => $value) {
        $fields .= html_writer::empty_tag('input', ['type' => 'hidden', 'name' => $name, 'value' => $value]);
    }
    $fields .= html_writer::div(
        html_writer::label(get_string('tasksearch', 'local_aitutor'), $id, false, ['class' => 'visually-hidden sr-only']) .
        \local_aitutor\output\ui::icon('i/search') .
        html_writer::empty_tag('input', ['type' => 'search', 'id' => $id, 'name' => 'q', 'value' => $query['q'] ?? '',
            'class' => 'form-control', 'placeholder' => get_string('tasksearch', 'local_aitutor'), 'autocomplete' => 'off']),
        'aitutor-search aitutor-filterbar__search');
    $select = function(string $name, array $options, string $label) use ($query): string {
        $sid = 'aitutor-f-' . $name;
        return html_writer::div(
            html_writer::label($label, $sid, false, ['class' => 'visually-hidden sr-only']) .
            html_writer::select($options, $name, $query[$name] ?? '', ['' => $label],
                ['id' => $sid, 'class' => 'form-select custom-select']),
            'aitutor-filterbar__field');
    };
    if ($skills) {
        // Topics by name; the option's value stays the tag, so a link with ?skill=<tag> keeps working.
        $fields .= $select('skill', array_map('s', \local_aitutor\skills::options(array_map('strval', $skills))),
            get_string('filter_allskills', 'local_aitutor'));
    }
    $fields .= $select('type', ['practice' => get_string('mode_practice', 'local_aitutor'),
        'socratic' => get_string('mode_socratic', 'local_aitutor')], get_string('filter_allmodes', 'local_aitutor'));
    if ($learner) {
        $states = [];
        foreach (['todo', 'done', 'correct', 'incorrect'] as $state) {
            $states[$state] = get_string('filter_state_' . $state, 'local_aitutor');
        }
        $fields .= $select('state', $states, get_string('filter_allstates', 'local_aitutor'));
    }
    // Without JS the button applies the filters; with JS they apply as they change (the button stays for the keyboard).
    $fields .= html_writer::tag('button', get_string('filter_apply', 'local_aitutor'),
        ['type' => 'submit', 'class' => 'btn btn-outline-secondary aitutor-filterbar__apply']);
    $clear = new moodle_url($action, $hidden);
    $fields .= html_writer::link($clear, get_string('filter_clear', 'local_aitutor'),
        ['class' => 'btn btn-link aitutor-filterbar__clear', 'data-aitutor-clearfilter' => '', 'hidden' => $query ? null : 'hidden']);
    return html_writer::tag('form', $fields, ['method' => 'get', 'action' => $action->out_omit_querystring(),
        'class' => 'aitutor-filterbar', 'role' => 'search', 'data-aitutor-filterform' => '']);
}
