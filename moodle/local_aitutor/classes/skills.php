<?php
// This file is part of the RAG AI tutor project (P3-06).

namespace local_aitutor;

defined('MOODLE_INTERNAL') || die();

/**
 * How a skill (topic) of the service's corpus is shown: its name, the area of mathematics it belongs to, a chip,
 * and the search over names. The service knows a skill by its tag ("Percent-Of", "junyi:statistics",
 * "khan:logarithms_1.5"); every page shows the name instead, from the language strings 'skill:<tag>'. A tag
 * without a name (a skill the corpus gained later) is shown as its words ("Logarithms 1.5").
 *
 * @package    local_aitutor
 * @license    http://www.gnu.org/copyleft/gpl.html GNU GPL v3 or later
 */
class skills {
    /** @var array<string, string[]> area => the corpus's skills in it (12/12/2026), in the order the picker shows */
    private const AREAS = [
        'number' => [
            'Absolute-Value', 'Addition-and-Subtraction-Integers', 'Addition-Whole-Numbers', 'Divisibility-Rules',
            'Division-Whole-Numbers', 'Expanded-Standard-and-Word-Notation', 'Exponents', 'Greatest-Common-Factor',
            'junyi:addition-subtraction', 'junyi:complex-numbers', 'junyi:exponents-radicals',
            'junyi:multiplication-division', 'khan:comparing_whole_numbers', 'khan:comparing_whole_numbers_2',
            'khan:cube_roots_2', 'khan:logarithms_1.5', 'Least-Common-Multiple',
            'Multiplication-and-Division-Integers', 'Multiplication-Whole-Numbers', 'Order-of-Operations-All',
            'Order-of-Operations-positive-reals', 'Prime-Factor', 'Prime-Number', 'Rounding', 'Scientific-Notation',
            'Square-Root', 'Subtraction-Whole-Numbers',
        ],
        'fraction' => [
            'Addition-and-Subtraction-Fractions', 'Addition-and-Subtraction-Positive-Decimals',
            'Conversion-of-Fraction-Decimals-Percents', 'Division-Fractions', 'Equivalent-Fractions',
            'Finding-Percents', 'Fraction-Of', 'junyi:decimals', 'junyi:fractions', 'junyi:rates-and-ratios',
            'Multiplication-and-Division-Positive-Decimals', 'Multiplication-Fractions', 'Ordering-Fractions',
            'Ordering-Positive-Decimals', 'Percent-Discount', 'Percent-Increase-or-Decrease', 'Percent-Of',
            'Proportion', 'Unit-Rate',
        ],
        'algebra' => [
            'Algebraic-Simplification', 'Choose-an-Equation-from-Given-Information', 'Combining-Like-Terms',
            'Distributive-Property', 'Equation-Solving-More-Than-Two-Steps', 'Equation-Solving-Two-or-Fewer-Steps',
            'Factoring-Polynomials-Standard', 'junyi:linear-equations-and-inequalitie', 'junyi:polynomials',
            'junyi:quadtratics', 'junyi:sequence_and_series', 'junyi:solving-linear-equations-and-inequalities',
            'junyi:systems-of-eq-and-ineq', 'khan:adding_and_subtracting_rational_expressions',
            'khan:adding_and_subtracting_rational_expressions_0.5',
            'khan:adding_and_subtracting_rational_expressions_1.5',
            'khan:adding_and_subtracting_rational_expressions_2',
            'khan:completing_the_square_in_quadratic_expressions', 'khan:extraneous_solutions',
            'khan:multiplying_and_dividing_rational_expressions_1',
            'khan:multiplying_and_dividing_rational_expressions_2',
            'khan:multiplying_and_dividing_rational_expressions_3', 'khan:multiplying_polynomials_0.5',
            'khan:partial_fraction_expansion_1', 'khan:simplifying_rational_expressions_2',
            'khan:solving_rational_equations_2', 'Linear-Equations', 'Multiplying-non-Monomial-Polynomials',
            'Pattern-Finding', 'Picking-Expressions-From-Choices', 'Polynomial-Factors',
            'Quadratic-Formula-to-Solve-Quadratic-Equation', 'Recognize-Linear-Pattern',
            'Simplifying-Expressions-positive-exponents', 'Solving-for-a-variable', 'Solving-Inequalities',
            'Solving-Systems-of-Linear-Equations', 'Substitution',
        ],
        'functions' => [
            'Composition-of-Function-Adding', 'Finding-Slope-From-Equation', 'Finding-Slope-from-Ordered-Pairs',
            'Finding-y-intercept-from-Linear-Equation', 'Intercept', 'junyi:algebra-functions',
            'junyi:conic-sections', 'khan:decasteljau', 'Midpoint', 'Parallel-and-Perpendicular-Lines',
            'Write-Linear-Equation-from-Ordered-Pairs',
        ],
        'geometry' => [
            'Area-Circle', 'Area-Irregular-Figure', 'Area-Parallelogram', 'Area-Rectangle',
            'Calculations-with-Similar-Figures', 'Circumference', 'Complementary-and-Supplementary-Angles',
            'junyi:area-perimeter-and-volume', 'junyi:circle-properties', 'junyi:pythagorean-theorem',
            'junyi:segments-and-angles', 'Perimeter-of-a-Polygon', 'Properties-and-Classification-Circle',
            'Volume-Prism', 'Volume-Rectangular-Prism',
        ],
        'trig' => [
            'junyi:trigonometry', 'khan:pythagorean_identities', 'khan:reciprocal_trig_funcs',
            'khan:trig_addition_identities',
        ],
        'stats' => [
            'Counting-Methods', 'junyi:probability', 'junyi:statistics', 'khan:expected_value', 'Mean', 'Median',
            'Mode', 'Probability-of-a-Single-Event', 'Probability-of-Two-Distinct-Events',
        ],
        'matrix' => [
            'junyi:vectors-matrix', 'khan:defined_and_undefined_matrix_operations',
            'khan:matrix_addition_and_subtraction', 'khan:matrix_determinant_2x2', 'khan:matrix_determinant_3x3',
            'khan:matrix_dimensions', 'khan:matrix_inverse_2x2', 'khan:matrix_inverse_3x3',
            'khan:multiplying_a_matrix_by_a_matrix', 'khan:multiplying_a_matrix_by_a_vector',
            'khan:scalar_matrix_multiplication',
        ],
        'chemistry' => [
            'khan:balancing_chemical_equations', 'khan:ideal_stoichiometry', 'khan:limiting_reagent_stoichiometry',
        ],
        'other' => [
            'junyi:logical-reasoning',
        ],
    ];

    /** @var array<string, string>|null tag => area, built from AREAS */
    private static ?array $areaof = null;

    /**
     * The skill's name in the current language; its words when it has none.
     *
     * @param string $tag
     * @return string plain text (escape it for HTML)
     */
    public static function label(string $tag): string {
        $id = 'skill:' . $tag;
        if (clean_param($id, PARAM_STRINGID) === $id && get_string_manager()->string_exists($id, 'local_aitutor')) {
            return get_string($id, 'local_aitutor');
        }
        return self::words($tag);
    }

    /**
     * A tag as words: the corpus prefix dropped, hyphens and underscores as spaces, the first letter capital.
     *
     * @param string $tag
     * @return string
     */
    public static function words(string $tag): string {
        $name = trim(preg_replace('/[\s_-]+/u', ' ', preg_replace('/^[a-z]+:/', '', trim($tag))));
        if ($name === '') {
            return trim($tag);
        }
        return \core_text::strtoupper(\core_text::substr($name, 0, 1)) . \core_text::substr($name, 1);
    }

    /**
     * The area a skill belongs to ('other' for a skill the map does not know).
     *
     * @param string $tag
     * @return string an area key of AREAS
     */
    public static function area(string $tag): string {
        if (self::$areaof === null) {
            self::$areaof = [];
            foreach (self::AREAS as $area => $tags) {
                self::$areaof += array_fill_keys($tags, $area);
            }
        }
        return self::$areaof[$tag] ?? 'other';
    }

    /**
     * Name of an area.
     *
     * @param string $area
     * @return string
     */
    public static function area_label(string $area): string {
        return get_string('skillarea_' . (array_key_exists($area, self::AREAS) ? $area : 'other'), 'local_aitutor');
    }

    /**
     * Every skill with a name, for the search of a task list (a task of another skill matches by its tag).
     *
     * @return string[]
     */
    public static function known(): array {
        return array_merge(...array_values(self::AREAS));
    }

    /**
     * Text folded for search: lower case, without diacritics ("Phần trăm" and "phan tram" fold alike).
     *
     * @param string $text
     * @return string
     */
    public static function fold(string $text): string {
        $text = str_replace(['đ', 'Đ'], 'd', \core_text::strtolower($text));
        if (class_exists('Normalizer')) {
            $text = preg_replace('/\p{Mn}+/u', '', \Normalizer::normalize($text, \Normalizer::FORM_D));
        }
        return trim(preg_replace('/[\s_:-]+/u', ' ', $text));
    }

    /**
     * What the search of a skill reads: its name and its tag (as words and as it is), folded; with $area, also its
     * area's name.
     *
     * @param string $tag
     * @param bool $area
     * @return string
     */
    public static function haystack(string $tag, bool $area = false): string {
        return self::fold(self::label($tag) . ' ' . self::words($tag) . ' ' . $tag .
            ($area ? ' ' . self::area_label(self::area($tag)) : ''));
    }

    /**
     * Skills that match a search: every word of the query is in the skill's name or tag, in any order. When no
     * skill matches so, the area's name counts too ("hình học" lists the geometry topics); not before, or
     * "phần trăm" would list every topic of the area named "…, phần trăm, …".
     *
     * @param string[] $tags
     * @param string $query
     * @return string[]
     */
    public static function search(array $tags, string $query): array {
        $words = array_filter(explode(' ', self::fold($query)), 'strlen');
        if (!$words) {
            return [];
        }
        foreach ([false, true] as $area) {
            $found = array_values(array_filter($tags, static function(string $tag) use ($words, $area): bool {
                $haystack = self::haystack($tag, $area);
                foreach ($words as $word) {
                    if (strpos($haystack, $word) === false) {
                        return false;
                    }
                }
                return true;
            }));
            if ($found) {
                return $found;
            }
        }
        return [];
    }

    /**
     * Skills as tag => name, sorted by name in the current language.
     *
     * @param string[] $tags
     * @return array<string, string>
     */
    public static function options(array $tags): array {
        $options = [];
        foreach (array_unique($tags) as $tag) {
            $options[(string)$tag] = self::label((string)$tag);
        }
        \core_collator::asort($options);
        return $options;
    }

    /**
     * Skills grouped by area, in the areas' order: area name => (tag => name, sorted by name).
     *
     * @param string[] $tags
     * @return array<string, array<string, string>>
     */
    public static function grouped(array $tags): array {
        $byarea = [];
        foreach (array_unique($tags) as $tag) {
            $byarea[self::area((string)$tag)][] = (string)$tag;
        }
        $groups = [];
        foreach (array_keys(self::AREAS) as $area) {
            if (!empty($byarea[$area])) {
                $groups[self::area_label($area)] = self::options($byarea[$area]);
            }
        }
        return $groups;
    }

    /**
     * Chip with the skill's name; the tag is its tooltip.
     *
     * @param string $tag
     * @return string HTML
     */
    public static function chip(string $tag): string {
        return output\ui::chip(s(self::label($tag)), 'neutral', 'i/competencies', ['title' => $tag]);
    }

    /**
     * Levels as a short list: [1, 2, 3, 5] -> "1–3, 5".
     *
     * @param int[] $levels
     * @return string
     */
    public static function levels_text(array $levels): string {
        $levels = array_values(array_unique(array_map('intval', $levels)));
        sort($levels);
        $parts = [];
        for ($i = 0, $n = count($levels); $i < $n; $i = $j + 1) {
            for ($j = $i; $j + 1 < $n && $levels[$j + 1] === $levels[$j] + 1; $j++) {
                continue;
            }
            $parts[] = $j > $i ? $levels[$i] . '–' . $levels[$j] : (string)$levels[$i];
        }
        return implode(', ', $parts);
    }

    /**
     * The topics a teacher may start a generation round on: those with exercises in the corpus the service grades on
     * its own (bank) and a level the generator may be asked for. A round on one of them serves every group of the
     * class: the generator the groups it reaches, the bank the others (flow.plan_requests, reason out_of_reach).
     * Without a measured curve no topic has a level and nothing is generated, so the bank alone decides. An older
     * service sends no catalog (null entries): every topic is offered.
     *
     * @param array $catalog client::catalog()
     * @return string[] tags, in the catalog's order
     */
    public static function offered(array $catalog): array {
        $curve = false;
        foreach ($catalog as $info) {
            $curve = $curve || ($info !== null && !empty($info['levels']));
        }
        $tags = [];
        foreach ($catalog as $tag => $info) {
            if ($info === null || ((int)($info['bank'] ?? 0) > 0 && (!$curve || !empty($info['levels'])))) {
                $tags[] = (string)$tag;
            }
        }
        return $tags;
    }
}
