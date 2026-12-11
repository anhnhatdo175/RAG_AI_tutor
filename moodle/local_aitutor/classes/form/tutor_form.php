<?php
// This file is part of the RAG AI tutor project (P3-06).

namespace local_aitutor\form;

defined('MOODLE_INTERNAL') || die();

global $CFG;
require_once($CFG->libdir . '/formslib.php');

/**
 * One learner message in the Socratic dialogue of a task (sent to /tutor).
 *
 * @package    local_aitutor
 * @license    http://www.gnu.org/copyleft/gpl.html GNU GPL v3 or later
 */
class tutor_form extends \moodleform {
    /**
     * Form definition.
     */
    protected function definition() {
        $mform = $this->_form;
        // practice.php finds the form by this attribute and submits it in place.
        $mform->updateAttributes(['data-aitutor' => 'tutor']);
        $mform->disable_form_change_checker();

        foreach (['courseid' => PARAM_INT, 'taskid' => PARAM_ALPHANUMEXT, 'clientkey' => PARAM_ALPHANUM] as $name => $type) {
            $mform->addElement('hidden', $name);
            $mform->setType($name, $type);
        }

        $label = !empty($this->_customdata['restart']) ? get_string('tutorrestart', 'local_aitutor')
            : get_string('tutormessage', 'local_aitutor');
        $mform->addElement('textarea', 'message', $label, ['rows' => 1, 'cols' => 60, 'maxlength' => 4000,
            'placeholder' => get_string('tutor_placeholder', 'local_aitutor')]);
        $mform->setType('message', PARAM_TEXT);
        $mform->addRule('message', null, 'required', null, 'client');

        $this->add_action_buttons(false, get_string('tutorsend', 'local_aitutor'));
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
        $message = trim((string)($data['message'] ?? ''));
        if ($message === '') {
            $errors['message'] = get_string('required');
        } else if (\core_text::strlen($message) > 4000) {
            $errors['message'] = get_string('maximumchars', '', 4000);
        }
        return $errors;
    }
}
