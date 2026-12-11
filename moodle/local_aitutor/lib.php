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
        old.replaceWith(document.importNode(fresh, true));
        return true;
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
