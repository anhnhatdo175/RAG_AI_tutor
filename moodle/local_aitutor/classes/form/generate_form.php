<?php
// This file is part of the RAG AI tutor project (P3-06).

namespace local_aitutor\form;

defined('MOODLE_INTERNAL') || die();

global $CFG;
require_once($CFG->libdir . '/formslib.php');

/**
 * Teacher constraints for a generation round (/rounds): skill, mode and tasks per group. The levels come from
 * the class's data, never from the teacher (the system flow, Chương 2).
 *
 * @package    local_aitutor
 * @license    http://www.gnu.org/copyleft/gpl.html GNU GPL v3 or later
 */
class generate_form extends \moodleform {
    /**
     * Form definition.
     */
    protected function definition() {
        $mform = $this->_form;
        // teacher.php finds the form by this attribute to show the waiting notice.
        // Labels above the fields (Moodle's full-width-labels): teacher.php lays the fields out in a grid.
        $mform->updateAttributes(['data-aitutor' => 'generate', 'class' => 'mform full-width-labels']);
        // Submitted in place, so the page is never left: no "unsaved changes" warning.
        $mform->disable_form_change_checker();

        $mform->addElement('hidden', 'courseid');
        $mform->setType('courseid', PARAM_INT);
        // The task list under the form: its status filter, page, search and filters stay after a round.
        foreach (['filter' => PARAM_ALPHA, 'taskpage' => PARAM_INT, 'q' => PARAM_TEXT, 'skill' => PARAM_TEXT,
                'type' => PARAM_ALPHA] as $name => $type) {
            $mform->addElement('hidden', $name);
            $mform->setType($name, $type);
        }

        // No form header: teacher.php puts the form in a card with its own title.
        // Only the skills of the service's corpus (/skills): a skill without source exercises cannot be grounded.
        // The empty first option keeps the skill unset until the teacher picks one; without it the
        // browser selects the first skill and "required" can never fail.
        $skills = $this->skills();
        $options = ['' => ''] + ($skills ? array_combine($skills, $skills) : []);
        $mform->addElement('autocomplete', 'skilltag', get_string('skilltag', 'local_aitutor'), $options, [
            'multiple' => false,
            'noselectionstring' => get_string('skilltag_choose', 'local_aitutor'),
        ]);
        $mform->setType('skilltag', PARAM_TEXT);
        $mform->addRule('skilltag', null, 'required', null, 'client');
        $mform->addHelpButton('skilltag', 'skilltag', 'local_aitutor');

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

        $this->add_action_buttons(false, get_string('generate', 'local_aitutor'));
    }

    /**
     * Skills of the service's catalog, as teacher.php loaded them.
     *
     * @return string[]
     */
    protected function skills(): array {
        $skills = $this->_customdata['skills'] ?? [];
        return array_values(array_unique(array_filter(array_map('trim', (array)$skills), 'strlen')));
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
        if (!in_array($skill, $this->skills(), true)) {
            $errors['skilltag'] = get_string('required');
        }
        $mode = (string)($data['mode'] ?? '');
        if (!in_array($mode, ['practice', 'socratic'], true)) {
            $errors['mode'] = get_string('required');
        }
        return $errors;
    }
}
