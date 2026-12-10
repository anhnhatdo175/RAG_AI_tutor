<?php
// This file is part of the RAG AI tutor project (P3-06).

namespace local_aitutor\form;

defined('MOODLE_INTERNAL') || die();

global $CFG;
require_once($CFG->libdir . '/formslib.php');

/**
 * Teacher constraints for a generation round (/rounds) or a fixed-level batch (/generate): skill, level,
 * number of tasks.
 *
 * @package    local_aitutor
 * @license    http://www.gnu.org/copyleft/gpl.html GNU GPL v3 or later
 */
class generate_form extends \moodleform {
    /** Level value of the generation round: the service picks the levels from the class's data. */
    const LEVEL_FROM_CLASS = 0;

    /**
     * Form definition.
     */
    protected function definition() {
        $mform = $this->_form;
        // teacher.php finds the form by this attribute to show the waiting notice.
        $mform->updateAttributes(['data-aitutor' => 'generate']);
        // Submitted in place, so the page is never left: no "unsaved changes" warning.
        $mform->disable_form_change_checker();

        $mform->addElement('hidden', 'courseid');
        $mform->setType('courseid', PARAM_INT);
        foreach (['filter' => PARAM_ALPHA, 'taskpage' => PARAM_INT] as $name => $type) {
            $mform->addElement('hidden', $name);
            $mform->setType($name, $type);
        }

        $mform->addElement('header', 'generateheader', get_string('generateheader', 'local_aitutor'));

        $skills = $this->_customdata['skills'] ?? null;
        if (!is_array($skills)) {
            $skills = preg_split('/\R/', (string)get_config('local_aitutor', 'skills'));
        }
        $skills = array_values(array_unique(array_filter(array_map('trim', $skills), 'strlen')));
        // The empty first option keeps the skill unset until the teacher picks one; without it the
        // browser selects the first skill and "required" can never fail.
        $options = ['' => ''] + ($skills ? array_combine($skills, $skills) : []);
        $mform->addElement('autocomplete', 'skilltag', get_string('skilltag', 'local_aitutor'), $options, [
            'tags' => true,
            'multiple' => false,
            'noselectionstring' => get_string('skilltag_choose', 'local_aitutor'),
        ]);
        $mform->setType('skilltag', PARAM_TEXT);
        $mform->addRule('skilltag', null, 'required', null, 'client');
        $mform->addHelpButton('skilltag', 'skilltag', 'local_aitutor');

        // The round (levels from the class's data) is the system's flow and the default; a fixed level for
        // the whole class stays available to the teacher.
        $levels = [self::LEVEL_FROM_CLASS => get_string('level0', 'local_aitutor')];
        foreach (array_keys(\local_aitutor\store::LEVELS) as $i) {
            $levels[$i] = get_string('level' . $i, 'local_aitutor');
        }
        $mform->addElement('select', 'level', get_string('level', 'local_aitutor'), $levels);
        $mform->setDefault('level', self::LEVEL_FROM_CLASS);
        $mform->addHelpButton('level', 'level', 'local_aitutor');

        $mform->addElement('select', 'mode', get_string('mode', 'local_aitutor'), [
            'practice' => get_string('mode_practice', 'local_aitutor'),
            'socratic' => get_string('mode_socratic', 'local_aitutor'),
        ]);
        $mform->setDefault('mode', 'practice');
        $mform->addHelpButton('mode', 'mode', 'local_aitutor');

        $counts = array_combine(range(1, 10), range(1, 10));
        $mform->addElement('select', 'count', get_string('count', 'local_aitutor'), $counts);
        $mform->setDefault('count', 5);
        $mform->addHelpButton('count', 'count', 'local_aitutor');

        // Only the v1 service reads the grade; teacher.php passes showgrade = false for v2.
        if ($this->_customdata['showgrade'] ?? true) {
            $mform->addElement('text', 'grade', get_string('grade', 'local_aitutor'), ['size' => 10]);
            $mform->setType('grade', PARAM_TEXT);
            $mform->addHelpButton('grade', 'grade', 'local_aitutor');
        }

        $this->add_action_buttons(false, get_string('generate', 'local_aitutor'));
    }

    /**
     * Validation.
     *
     * @param array $data
     * @param array $files
     * @return array
     */
    public function validation($data, $files) {
        $errors = parent::validation($data, $files);
        $skill = trim((string)($data['skilltag'] ?? ''));
        if ($skill === '' || \core_text::strlen($skill) > 200) {
            $errors['skilltag'] = get_string('required');
        }
        $level = (int)($data['level'] ?? self::LEVEL_FROM_CLASS);
        if ($level !== self::LEVEL_FROM_CLASS && !array_key_exists($level, \local_aitutor\store::LEVELS)) {
            $errors['level'] = get_string('required');
        }
        return $errors;
    }
}
