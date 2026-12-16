<?php
// This file is part of the RAG AI tutor project (P3-06).

namespace local_aitutor\output;

/**
 * Building blocks of the plugin pages: Material Design 3 patterns (cards, chips, linear progress, stat tiles,
 * segmented navigation, empty states) drawn with the site theme's own tokens, see styles.css.
 *
 * Every method returns HTML. Texts given as $html are already escaped.
 *
 * @package    local_aitutor
 * @license    http://www.gnu.org/copyleft/gpl.html GNU GPL v3 or later
 */
class ui {
    /** Tones of chips, progress bars and tiles; they map onto the theme's feedback colours. */
    const TONES = ['neutral', 'primary', 'success', 'danger', 'warning', 'info'];

    /**
     * A decorative core icon (Font Awesome in Boost), hidden from screen readers.
     *
     * @param string $key core icon, e.g. i/edit
     * @param string $class more classes
     * @return string HTML
     */
    public static function icon(string $key, string $class = ''): string {
        global $OUTPUT;
        return $OUTPUT->pix_icon($key, '', 'moodle', ['class' => trim('aitutor-icon ' . $class)]);
    }

    /**
     * Tone name from a Bootstrap colour name (the plugin used Bootstrap badges before).
     *
     * @param string $colour success, danger, warning, primary, info, secondary, light
     * @return string a value of TONES
     */
    public static function tone(string $colour): string {
        return in_array($colour, self::TONES, true) ? $colour : 'neutral';
    }

    /**
     * A chip: a short label with an optional leading icon (M3 assist chip, not interactive).
     *
     * @param string $html label, escaped
     * @param string $tone a value of TONES (Bootstrap colour names are accepted)
     * @param string $icon core icon key, or empty
     * @param array $attributes more attributes
     * @return string HTML
     */
    public static function chip(string $html, string $tone = 'neutral', string $icon = '', array $attributes = []): string {
        $tone = self::tone($tone);
        $class = trim('aitutor-chip aitutor-chip--' . $tone . ' ' . ($attributes['class'] ?? ''));
        unset($attributes['class']);
        return \html_writer::span(($icon !== '' ? self::icon($icon) : '') . \html_writer::span($html, 'aitutor-chip__label'),
            $class, $attributes);
    }

    /**
     * A row of chips.
     *
     * @param string[] $chips HTML of each chip (empty strings are skipped)
     * @param string $class more classes
     * @return string HTML, empty when there is no chip
     */
    public static function chips(array $chips, string $class = ''): string {
        $chips = array_filter($chips, 'strlen');
        return $chips ? \html_writer::div(implode('', $chips), trim('aitutor-chips ' . $class)) : '';
    }

    /**
     * A card (M3 elevated or tonal card).
     *
     * @param string $body HTML
     * @param string $class more classes, e.g. aitutor-card--tonal
     * @param array $attributes more attributes
     * @return string HTML
     */
    public static function card(string $body, string $class = '', array $attributes = []): string {
        return \html_writer::div($body, trim('aitutor-card ' . $class), $attributes);
    }

    /**
     * The head of a card or section: an optional icon, a title, a supporting line and trailing content.
     *
     * @param string $title escaped
     * @param string $subtitle HTML, or empty
     * @param string $icon core icon key, or empty
     * @param string $trailing HTML at the end of the line (a button, a count), or empty
     * @param int $level heading level
     * @return string HTML
     */
    public static function head(string $title, string $subtitle = '', string $icon = '', string $trailing = '',
            int $level = 3): string {
        $text = \html_writer::tag('h' . $level, $title, ['class' => 'aitutor-head__title']);
        if ($subtitle !== '') {
            $text .= \html_writer::div($subtitle, 'aitutor-head__subtitle');
        }
        $lead = $icon !== '' ? \html_writer::span(self::icon($icon), 'aitutor-head__icon') : '';
        return \html_writer::div($lead . \html_writer::div($text, 'aitutor-head__text') .
            ($trailing !== '' ? \html_writer::div($trailing, 'aitutor-head__trailing') : ''), 'aitutor-head');
    }

    /**
     * A linear progress indicator (M3): a rounded track and one bar.
     *
     * @param float $fraction 0..1
     * @param string $tone a value of TONES
     * @param string $label accessible name
     * @param string $class more classes
     * @return string HTML
     */
    public static function progress(float $fraction, string $tone, string $label, string $class = ''): string {
        $pct = (int)round(100 * max(0.0, min(1.0, $fraction)));
        return \html_writer::div(\html_writer::div('', 'aitutor-progress__bar', ['style' => "width: {$pct}%"]),
            trim('aitutor-progress aitutor-progress--' . self::tone($tone) . ' ' . $class),
            ['role' => 'progressbar', 'aria-valuenow' => $pct, 'aria-valuemin' => 0, 'aria-valuemax' => 100,
                'aria-label' => $label]);
    }

    /**
     * A stat tile: a big value, its label and an icon.
     *
     * @param string $value escaped, e.g. "7"
     * @param string $label escaped
     * @param string $icon core icon key
     * @param string $tone a value of TONES
     * @param string $suffix escaped, shown small after the value (e.g. "/ 464"), or empty
     * @param string $footer HTML under the tile (e.g. a progress bar), or empty
     * @return string HTML
     */
    public static function stat(string $value, string $label, string $icon, string $tone = 'primary',
            string $suffix = '', string $footer = ''): string {
        $number = \html_writer::span($value, 'aitutor-stat__value') .
            ($suffix !== '' ? \html_writer::span($suffix, 'aitutor-stat__suffix') : '');
        return \html_writer::div(
            \html_writer::div(
                \html_writer::span(self::icon($icon), 'aitutor-stat__icon') .
                \html_writer::div(\html_writer::div($number) . \html_writer::div($label, 'aitutor-stat__label')),
                'aitutor-stat__main') . $footer,
            'aitutor-stat aitutor-stat--' . self::tone($tone));
    }

    /**
     * Stat tiles in a responsive grid.
     *
     * @param string[] $tiles HTML of each tile
     * @return string HTML
     */
    public static function stats(array $tiles): string {
        return \html_writer::div(implode('', $tiles), 'aitutor-stats');
    }

    /**
     * An empty state: an icon, a title, a line of text and an optional action.
     *
     * @param string $icon core icon key
     * @param string $title escaped
     * @param string $text HTML, or empty
     * @param string $action HTML (a button), or empty
     * @return string HTML
     */
    public static function empty_state(string $icon, string $title, string $text = '', string $action = ''): string {
        return \html_writer::div(
            \html_writer::div(self::icon($icon), 'aitutor-empty__icon') .
            \html_writer::div($title, 'aitutor-empty__title') .
            ($text !== '' ? \html_writer::div($text, 'aitutor-empty__text') : '') .
            ($action !== '' ? \html_writer::div($action, 'mt-3') : ''),
            'aitutor-empty', ['role' => 'status']);
    }

    /**
     * A link styled as a button, with an optional leading icon.
     *
     * @param \moodle_url $url
     * @param string $text escaped
     * @param string $style filled, tonal, outlined or text
     * @param string $icon core icon key, or empty
     * @param array $attributes more attributes
     * @return string HTML
     */
    public static function button(\moodle_url $url, string $text, string $style = 'filled', string $icon = '',
            array $attributes = []): string {
        $classes = ['filled' => 'btn btn-primary', 'tonal' => 'btn aitutor-btn-tonal',
            'outlined' => 'btn btn-outline-secondary', 'text' => 'btn btn-link'];
        $class = trim('aitutor-btn ' . ($classes[$style] ?? $classes['filled']) . ' ' . ($attributes['class'] ?? ''));
        unset($attributes['class']);
        return \html_writer::link($url, ($icon !== '' ? self::icon($icon) : '') . \html_writer::span($text),
            ['class' => $class] + $attributes);
    }

    /**
     * Header of a plugin page: the title, a supporting line and the navigation between the plugin pages.
     *
     * @param \stdClass $course
     * @param \context $context
     * @param string $active practice, profile or teacher
     * @param string $subtitle escaped, or empty
     * @return string HTML
     */
    public static function page_header(\stdClass $course, \context $context, string $active, string $subtitle = ''): string {
        global $OUTPUT;
        $title = $OUTPUT->heading(get_string('pluginname', 'local_aitutor'), 2, 'aitutor-page__title');
        if ($subtitle !== '') {
            $title .= \html_writer::div($subtitle, 'aitutor-page__subtitle');
        }
        return \html_writer::div(\html_writer::div($title, 'aitutor-page__text') . self::page_nav($course, $context, $active),
            'aitutor-page');
    }

    /**
     * Navigation between the plugin pages the user may open, as an M3 segmented button.
     *
     * @param \stdClass $course
     * @param \context $context
     * @param string $active practice, profile or teacher
     * @return string HTML, empty when the user can open only one page
     */
    public static function page_nav(\stdClass $course, \context $context, string $active): string {
        $manage = has_capability('local/aitutor:manage', $context);
        $pages = [];
        if (has_capability('local/aitutor:practice', $context)) {
            $pages['practice'] = ['/local/aitutor/practice.php', 'i/edit', get_string('tab_practice', 'local_aitutor')];
        }
        if ($manage || has_capability('local/aitutor:practice', $context)) {
            $pages['profile'] = ['/local/aitutor/profile.php', 'i/report',
                get_string($manage ? 'tab_class' : 'tab_profile', 'local_aitutor')];
        }
        if ($manage) {
            $pages['teacher'] = ['/local/aitutor/teacher.php', 'i/grading', get_string('tab_teacher', 'local_aitutor')];
        }
        if (count($pages) < 2) {
            return '';
        }
        $items = '';
        foreach ($pages as $name => [$script, $icon, $label]) {
            $current = $name === $active;
            $items .= \html_writer::link(new \moodle_url($script, ['courseid' => $course->id]),
                self::icon($current ? 't/check' : $icon) . \html_writer::span($label),
                ['class' => 'aitutor-segment' . ($current ? ' is-selected' : ''),
                    'aria-current' => $current ? 'page' : null]);
        }
        return \html_writer::tag('nav', $items, ['class' => 'aitutor-segmented',
            'aria-label' => get_string('pluginname', 'local_aitutor')]);
    }

    /**
     * Mastery band of a value, as the profile and the class overview colour it.
     *
     * @param float $mastery 0..1
     * @return array [tone, language string]
     */
    public static function mastery_band(float $mastery): array {
        if ($mastery >= 0.8) {
            return ['success', 'band_high'];
        }
        return $mastery < 0.4 ? ['danger', 'band_low'] : ['warning', 'band_mid'];
    }

    /**
     * A formula between dollars, as the Khan exercises of the bank and the tutor's replies write it: $$..$$ for
     * display, or a $..$ pair that holds a TeX sign ($\dfrac{1}{2}$, $x^2$) or is tight the way Pandoc reads it, with
     * no space inside either dollar and no digit after the closing one ($x$, $3x + 1 = 7$), and no word in it.
     * Money stays text: in "$15 and $20" the pair holds no TeX sign and its second dollar has a space before it, in
     * "($6), giá 15$" it holds a word, and an escaped dollar (\$15) never opens or closes a formula. Group 1 is a
     * display formula, group 2 or 3 an inline one; a formula may run over several lines.
     */
    private const FORMULA = '/\$\$(.+?)\$\$'
        . '|(?<![\\\\$])\$(?!\$)([^$]*[\\\\^_{][^$]*)(?<!\\\\)\$'
        . '|(?<![\\\\$])\$(?![\s$])(?![^$]*\p{L}{3})([^$]*[^\s$\\\\])\$(?!\d)/us';

    /**
     * Markdown with maths, filtered for display: the maths is kept away from Markdown (which would eat its
     * backslashes) and put back between \( \) or \[ \], the delimiters the MathJax filter of Moodle reads.
     *
     * @param string $text Markdown
     * @return string HTML
     */
    public static function rich(string $text): string {
        // Corpus worked examples sometimes end with bare LaTeX ("Answer: \frac{24}{7}") without $ delimiters.
        $text = preg_replace_callback('/^(\s*Answer:\s*)([^\n$]*\\\\[a-zA-Z]+[^\n$]*)$/m',
            fn(array $m): string => $m[1] . '$' . trim($m[2]) . '$', $text);
        $math = [];
        $text = preg_replace_callback(self::FORMULA, function(array $m) use (&$math): string {
            $key = 'aitutormath' . count($math) . 'z';
            $math[$key] = ($m[1] ?? '') !== '' ? '\[' . $m[1] . '\]' : '\(' . ($m[2] ?? '') . ($m[3] ?? '') . '\)';
            return $key;
        }, $text);
        // Plain-text multiplication (e.g. "2*3.50 ... 1.5*2") would otherwise be parsed as Markdown italics.
        $text = preg_replace('/(?<=\d|\))([ \t]*)\*([ \t]*)(?=\d|\(|\$)/', '$1×$2', $text);
        $html = markdown_to_html($text);
        if ($math) {
            $html = strtr($html, array_map('s', $math));
        }
        return format_text($html, FORMAT_HTML);
    }

    /**
     * A one-line plain text preview of a task prompt: Markdown marks dropped, maths read as text, shortened.
     *
     * @param string $text Markdown
     * @param int $length
     * @return string escaped
     */
    public static function preview(string $text, int $length): string {
        // The formulas of rich(). In an excerpt cut inside a formula the dollars that are left do not pair wrongly:
        // in "\end{eqnarray} $ Add $\blue{3a}$ to" the pair "$ Add $" is neither tight nor TeX.
        $text = preg_replace_callback(self::FORMULA,
            fn(array $m): string => self::tex_plain(($m[1] ?? '') . ($m[2] ?? '') . ($m[3] ?? '')), $text);
        if (preg_match('/\\\\[a-zA-Z]/', $text)) {
            // TeX left over: an unpaired $ (an excerpt cut inside a formula). Read the rest as TeX too.
            $text = self::tex_plain(preg_replace('/(?<!\\\\)\$/', '', $text));
        }
        $text = str_replace('\\$', '$', $text);
        $text = preg_replace('/[*`#>]+|(?<!\w)_+|_+(?!\w)/u', '', $text);
        $text = trim(preg_replace('/\s+/u', ' ', $text));
        return s(shorten_text($text, $length));
    }

    /**
     * TeX of a formula read as plain text: \dfrac{1}{2} becomes 1/2, \times becomes ×, colours (\color, Khan's \blue{..})
     * are dropped, the steps of an eqnarray are separated by semicolons.
     *
     * @param string $tex
     * @return string
     */
    public static function tex_plain(string $tex): string {
        // Environments (Khan's eqnarray steps): drop \begin{..} and \end{..}, a TeX line break separates the steps,
        // alignment marks go.
        $tex = preg_replace('/\\\\(?:begin|end)(?:\{[^{}]*\}|\{?[^{}]*$)/', ' ', $tex);
        $tex = str_replace(['\\\\', '&'], ['; ', ' '], $tex);
        $tex = preg_replace('/\\\\(?:color|textcolor)\{[^{}]*\}/', '', $tex);
        for ($i = 0; $i < 3; $i++) {
            $tex = preg_replace('/\\\\[dt]?frac\{([^{}]*)\}\{([^{}]*)\}/', '($1)/($2)', $tex);
            $tex = preg_replace('/\\\\sqrt\{([^{}]*)\}/', '√($1)', $tex);
        }
        $tex = preg_replace('/\((\w+)\)\/\((\w+)\)/u', '$1/$2', $tex);
        $tex = strtr($tex, ['^\\circ' => '°', '\\%' => '%', '\\$' => '$', '\\,' => ' ', '\\;' => ' ', '\\!' => '']);
        // A command by its whole name (\pi is not the start of \pink): a symbol, else nothing (colours, spacing).
        $symbols = ['times' => '×', 'cdot' => '·', 'div' => '÷', 'pm' => '±', 'leq' => '≤', 'le' => '≤', 'geq' => '≥',
            'ge' => '≥', 'neq' => '≠', 'ne' => '≠', 'approx' => '≈', 'pi' => 'π', 'degree' => '°', 'qquad' => ' ',
            'quad' => ' '];
        $tex = preg_replace_callback('/\\\\([a-zA-Z]+)/', fn(array $m): string => $symbols[$m[1]] ?? '', $tex);
        $tex = preg_replace('/\s*;(\s*;)+/', ';', str_replace(['{', '}'], '', $tex));
        return trim($tex);
    }
}
