<?php
// This file is part of the RAG AI tutor project (P3-06).

/**
 * Upgrade steps for local_aitutor.
 *
 * @package    local_aitutor
 * @license    http://www.gnu.org/copyleft/gpl.html GNU GPL v3 or later
 */

defined('MOODLE_INTERNAL') || die();

/**
 * Upgrade the plugin tables.
 *
 * @param int $oldversion
 * @return bool
 */
function xmldb_local_aitutor_upgrade($oldversion) {
    global $DB;
    $dbman = $DB->get_manager();

    if ($oldversion < 2026120200) {
        // Tasks: generation mode, first Socratic question and the cited chunks.
        $table = new xmldb_table('local_aitutor_task');
        $fields = [
            new xmldb_field('mode', XMLDB_TYPE_CHAR, '20', null, XMLDB_NOTNULL, null, 'practice', 'docids'),
            new xmldb_field('question', XMLDB_TYPE_TEXT, null, null, null, null, null, 'mode'),
            new xmldb_field('citations', XMLDB_TYPE_TEXT, null, null, null, null, null, 'question'),
        ];
        foreach ($fields as $field) {
            if (!$dbman->field_exists($table, $field)) {
                $dbman->add_field($table, $field);
            }
        }

        // Socratic dialogue turns.
        $table = new xmldb_table('local_aitutor_turn');
        $table->add_field('id', XMLDB_TYPE_INTEGER, '10', null, XMLDB_NOTNULL, XMLDB_SEQUENCE, null);
        $table->add_field('courseid', XMLDB_TYPE_INTEGER, '10', null, XMLDB_NOTNULL, null, null);
        $table->add_field('userid', XMLDB_TYPE_INTEGER, '10', null, XMLDB_NOTNULL, null, null);
        $table->add_field('taskid', XMLDB_TYPE_CHAR, '64', null, XMLDB_NOTNULL, null, null);
        $table->add_field('sessionid', XMLDB_TYPE_CHAR, '64', null, XMLDB_NOTNULL, null, null);
        $table->add_field('clientkey', XMLDB_TYPE_CHAR, '64', null, null, null, null);
        $table->add_field('role', XMLDB_TYPE_CHAR, '10', null, XMLDB_NOTNULL, null, null);
        $table->add_field('content', XMLDB_TYPE_TEXT, null, null, null, null, null);
        $table->add_field('status', XMLDB_TYPE_CHAR, '20', null, null, null, null);
        $table->add_field('complete', XMLDB_TYPE_INTEGER, '1', null, XMLDB_NOTNULL, null, '0');
        $table->add_field('timecreated', XMLDB_TYPE_INTEGER, '10', null, XMLDB_NOTNULL, null, '0');
        $table->add_key('primary', XMLDB_KEY_PRIMARY, ['id']);
        $table->add_key('courseid', XMLDB_KEY_FOREIGN, ['courseid'], 'course', ['id']);
        $table->add_key('userid', XMLDB_KEY_FOREIGN, ['userid'], 'user', ['id']);
        $table->add_index('usertask', XMLDB_INDEX_NOTUNIQUE, ['userid', 'taskid']);
        $table->add_index('clientkey', XMLDB_INDEX_NOTUNIQUE, ['clientkey']);
        if (!$dbman->table_exists($table)) {
            $dbman->create_table($table);
        }

        upgrade_plugin_savepoint(true, 2026120200, 'local', 'aitutor');
    }

    if ($oldversion < 2026121101) {
        // Skills come from the service's catalog only: the fallback list of the settings page is gone.
        unset_config('skills', 'local_aitutor');
        upgrade_plugin_savepoint(true, 2026121101, 'local', 'aitutor');
    }

    if ($oldversion < 2026121600) {
        $table = new xmldb_table('local_aitutor_attempt');
        foreach (['assisted' => '1', 'helpturns' => '10', 'hintlevelmax' => '10'] as $name => $length) {
            $field = new xmldb_field($name, XMLDB_TYPE_INTEGER, $length);
            if (!$dbman->field_exists($table, $field)) {
                $dbman->add_field($table, $field);
            }
        }
        upgrade_plugin_savepoint(true, 2026121600, 'local', 'aitutor');
    }

    if ($oldversion < 2026121601) {
        $table = new xmldb_table('local_aitutor_turn');
        $field = new xmldb_field('examples', XMLDB_TYPE_TEXT, null, null, null, null, null, 'content');
        if (!$dbman->field_exists($table, $field)) {
            $dbman->add_field($table, $field);
        }
        upgrade_plugin_savepoint(true, 2026121601, 'local', 'aitutor');
    }

    return true;
}
