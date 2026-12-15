<?php
// This file is part of the RAG AI tutor project (P3-06).

/**
 * English strings for local_aitutor.
 *
 * @package    local_aitutor
 * @license    http://www.gnu.org/copyleft/gpl.html GNU GPL v3 or later
 */

defined('MOODLE_INTERNAL') || die();

$string['pluginname'] = 'AI tutor';
$string['aitutor:manage'] = 'Generate and review AI tutor tasks';
$string['aitutor:practice'] = 'Practise AI tutor tasks';

// Settings.
$string['serviceurl'] = 'Service URL';
$string['serviceurl_desc'] = 'Base URL of the tutoring service. From the Moodle Docker containers the service on the host is http://host.docker.internal:8800.';
$string['servicetoken'] = 'Service token';
$string['servicetoken_desc'] = 'Same value as SERVICE_TOKEN in the service .env file. Sent as "Authorization: Bearer".';
$string['idsalt'] = 'Pseudonym salt';
$string['idsalt_desc'] = 'Secret used to turn Moodle user and course ids into pseudonyms before they are sent. Do not change it after learners have started, or their history in the service is lost.';
$string['timeout'] = 'Request timeout (seconds)';
$string['timeout_desc'] = 'A generation round takes about 30–60 seconds per task, so a round of three groups can take several minutes. 900 seconds is a safe value.';
$string['skill_catalog_unavailable'] = 'Could not load the skills of the corpus ({$a}); tasks can be generated again once the service answers.';
$string['skill_catalog_empty'] = 'The corpus has no exercises with mapped skills.';
$string['generate_unavailable'] = 'Tasks cannot be generated now: the skill list of the service could not be loaded.';

// Errors.
$string['error_notconfigured'] = 'The AI tutor is not configured: set the service URL and token in the plugin settings.';
$string['error_nosalt'] = 'The AI tutor is not configured: set the pseudonym salt in the plugin settings.';
$string['error_unreachable'] = 'The tutoring service cannot be reached ({$a}).';
$string['error_httperror'] = 'The tutoring service refused the request ({$a}).';
$string['error_badresponse'] = 'The tutoring service sent an answer that is not JSON.';
$string['formexpired'] = 'This form is no longer valid. Reload the page and try again.';
$string['notenrolled'] = 'This user is not enrolled in the course.';

// Pages.
$string['teacherpage'] = 'AI tutor: tasks';
$string['practicepage'] = 'AI tutor: practice';
$string['profilepage'] = 'AI tutor: profile';
$string['task_sync'] = 'Send quiz answers and pending attempts to the tutoring service';

// Teacher page.
$string['generateheader'] = 'Generate tasks';
$string['skilltag'] = 'Topic';
$string['skilltag_help'] = 'Skills with source exercises in the corpus of the service. Type to search.';
$string['skilltag_choose'] = 'Choose a skill';
$string['count_help'] = 'The service picks the levels from the class data. For each learner it counts the unseen tasks of the class pool whose predicted success lies in the zone of proximal development (ZPD). The learners short of them are cut into at most three groups by mastery; each group has a target difficulty d* (predicted success 0.7). The service generates this many tasks for each group whose d* the measured difficulty curve of the generator reaches (within 0.10), and only from a source exercise near that level; the bank serves the other groups. The first round adds the auto-graded bank exercises of the skill to the class pool.';
$string['roundrunning'] = 'Planning the class round and generating for the groups that need tasks (about 30–60 seconds per task)… Do not reload the page.';
$string['roundsummary'] = 'Generation round: {$a->lacking}/{$a->size} learners lacked tasks at their level. The class pool holds {$a->bank} bank exercises; {$a->new} new task(s) generated, {$a->review} need editing before approval.';
$string['roundgroup_generate'] = 'Group of {$a->learners} (d* = {$a->dstar}): {$a->count} task(s) requested at level {$a->level}.';
$string['roundgroup_bank'] = 'Group of {$a->learners} (d* = {$a->dstar}): the generator does not reach this difficulty; the bank serves it.';
$string['roundgroup_nobank'] = 'Group of {$a->learners} (d* = {$a->dstar}): the skill has no auto-graded bank exercise, so {$a->count} task(s) are requested at the nearest level ({$a->level}).';
$string['roundgroup_nocurve'] = 'Group of {$a->learners} (d* = {$a->dstar}): the difficulty curve of the generator has not been measured; the bank serves it.';
$string['roundgroup_nosource'] = 'Group of {$a->learners} (d* = {$a->dstar}): the skill has neither an auto-graded bank exercise nor a reference exercise near a level the generator reaches, so no task can be prepared for it; add tasks by hand.';
$string['bankpoolinfo'] = 'The class pool also holds {$a} bank exercise(s) (with an answer key, no review needed); learners see them on the practice page.';
$string['source_bank'] = 'Bank';
$string['level1'] = '1 (very easy)';
$string['level2'] = '2 (easy)';
$string['level3'] = '3 (medium)';
$string['level4'] = '4 (hard)';
$string['level5'] = '5 (very hard)';
$string['count'] = 'Tasks per group';
$string['generate'] = 'Generate';
$string['duplicateprompt'] = 'Same prompt as another task';
$string['emptyprompt'] = 'This task has no prompt (its generation failed). Edit it or reject it.';
$string['softfailed'] = 'The page could not be updated. Reload it to see the current state.';
$string['grading'] = 'Grading your answer…';
$string['tasklist'] = 'Tasks of this course';
$string['notasks'] = 'No task yet. Use the form above.';
$string['attempts'] = 'Attempts';
$string['needsreview_help'] = 'The model output failed a check. If the task fields are blank, no usable prompt was generated; enter the task and a new answer key, or reject it.';
$string['edittask'] = 'Edit task';
$string['prompt'] = 'Task';
$string['prompt_placeholder'] = 'Enter the complete task prompt.';
$string['hints'] = 'Hints';
$string['hints_help'] = 'One hint per line, at most 10.';
$string['reason'] = 'Why this task';
$string['answerkey'] = 'Answer key';
$string['answerkey_help'] = 'The current answer key is prefilled from the service. Edit it if needed; leave it blank to keep the current value. Only teachers can see this field; learners cannot.';
$string['answerkey_placeholder'] = 'Enter the correct answer for this new task.';
$string['review_empty_task'] = 'The service did not return a usable task, so the task fields are blank. Enter the complete prompt and its answer key, save, then approve it—or reject the task.';
$string['toomanyhints'] = 'At most 10 hints.';
$string['review_approve'] = 'Approve';
$string['review_edit'] = 'Edit';
$string['review_reject'] = 'Reject';
$string['review_approve_done'] = 'Task approved: learners can now practise it.';
$string['review_reject_done'] = 'Task rejected.';
$string['review_edit_done'] = 'Task saved as draft. Approve it to give it to learners.';

// Statuses.
$string['status_draft'] = 'Draft';
$string['status_needs_review'] = 'Needs review';
$string['status_approved'] = 'Approved';
$string['status_rejected'] = 'Rejected';
$string['status_pending'] = 'Waiting to be sent';
$string['status_graded'] = 'Graded';
$string['status_processing'] = 'Processing';
$string['statusinfo_pending'] = 'The service could not be reached. Your answer is saved and will be graded automatically.';
$string['statusinfo_needs_review'] = 'Your teacher will check this answer.';
$string['statusinfo_processing'] = 'Your answer is being graded. Reload the page in a moment.';
$string['statusinfo_rejected'] = 'The service did not accept this answer.';

// Practice page.
$string['nopractice'] = 'No task has been approved for this course yet.';
$string['lastresult'] = 'Last result';
$string['start'] = 'Start';
$string['tryagain'] = 'Try again';
$string['nexttask'] = 'Next task';
$string['viewresult'] = 'See result';
$string['nonexttask'] = 'You have answered every task of this course.';
$string['youranswer'] = 'Your answer';
$string['submitanswer'] = 'Submit answer';
$string['savedforlater'] = 'The tutoring service is not available. Your answer is saved and will be graded later.';
$string['result'] = 'Result';
$string['correct'] = 'Correct';
$string['incorrect'] = 'Not correct';
$string['newmastery'] = 'Your mastery';
$string['masterybefore'] = 'Before';
$string['masteryafter'] = 'After';
$string['showhints'] = 'Show hints';
$string['sources'] = 'Sources';
$string['backtolist'] = 'Back to the task list';

// Profile page.
$string['nolearners'] = 'No learner in this course.';
$string['viewprofile'] = 'View profile';
$string['totalattempts'] = 'Answers graded by the service: {$a}';
$string['coldstart'] = 'Getting started';
$string['weakskills'] = 'Weak skills';
$string['strongskills'] = 'Strong skills';
$string['mastery'] = 'Mastery';
$string['practisedskills'] = 'Practised skills';
$string['allskills'] = 'All skills ({$a})';
$string['history'] = 'Latest answers';

// Privacy.
$string['privacy:metadata:attempt'] = 'Answers given by learners on AI tutor tasks.';
$string['privacy:metadata:attempt:userid'] = 'The learner.';
$string['privacy:metadata:attempt:taskid'] = 'The task answered.';
$string['privacy:metadata:attempt:answer'] = 'The answer given.';
$string['privacy:metadata:attempt:correct'] = 'Whether the answer was correct.';
$string['privacy:metadata:attempt:feedback'] = 'The feedback returned by the service.';
$string['privacy:metadata:attempt:masteryafter'] = 'Skill mastery after the answer.';
$string['privacy:metadata:attempt:timecreated'] = 'When the answer was given.';
$string['privacy:metadata:task'] = 'Tasks generated for a course.';
$string['privacy:metadata:task:createdby'] = 'The teacher who generated the task.';
$string['privacy:metadata:service'] = 'Answers are sent to the tutoring service for grading and the learner model. Users are identified only by a keyed pseudonym.';
$string['privacy:metadata:service:pseudonym'] = 'HMAC pseudonym of the Moodle user id.';
$string['privacy:metadata:service:answer'] = 'The answer given.';
$string['privacy:metadata:service:message'] = 'Messages written to the Socratic tutor.';
$string['privacy:metadata:turn'] = 'Socratic dialogue between a learner and the tutor on a task.';
$string['privacy:metadata:turn:userid'] = 'The learner.';
$string['privacy:metadata:turn:content'] = 'A message of the learner or a reply of the tutor.';

// Modes and sources (teacher and practice pages).
$string['mode'] = 'Mode';
$string['mode_help'] = 'Practice: the learner answers and the service grades the answer. Socratic: the learner also gets a tutor that asks one question at a time and gives hints step by step, without the answer; the final answer is graded as in practice mode.';
$string['mode_practice'] = 'Practice';
$string['mode_socratic'] = 'Socratic';
$string['firstquestion'] = 'First tutor question';
$string['citationexcerpts'] = 'Show the {$a} cited excerpt(s)';

// Recommendations (Layer 4 ranking of the approved tasks).
$string['recommended'] = 'Recommended for you';
$string['recommendednext'] = 'Recommended next tasks';
$string['recommended_help'] = 'The service ranks open tasks using your mastery and predicted chance of success. With the current v2 model, tasks with a predicted success rate near 70% are prioritized.';
$string['norecommendation'] = 'Personal recommendations are not available right now; the tasks are listed in the order they were given.';
$string['rankreason'] = 'mastery of {$a->skill} {$a->mastery}, task difficulty {$a->difficulty} (Δ = {$a->delta}), predicted chance of success {$a->phat}.';
$string['rankcoldstart'] = 'No answer yet, so mastery starts at the average of the skill.';
$string['zpd_in'] = 'Right level';
$string['zpd_near'] = 'Close to your level';
$string['zpd_stretch'] = 'A stretch';
$string['zpd_easy'] = 'Review';
$string['zpd_hard'] = 'Hard for now';
$string['nextwhy'] = 'Next task chosen for you:';

// Socratic tutor.
$string['tutorpanel'] = 'Socratic tutor';
$string['tutorpanel_help'] = 'Share your reasoning to get guidance. Submit the final answer separately below.';
$string['finalanswer'] = 'Final answer (graded)';
$string['finalanswer_help'] = 'Only this answer is graded and changes your mastery. You can submit it at any time, with or without the tutor.';

// Learner pages: progress, results, plain-word reasons.
$string['progresssummary'] = 'You have answered {$a->done} of {$a->total} tasks, {$a->correct} of them correctly.';
$string['alltasks'] = 'All tasks';
$string['notstarted'] = 'Not started';
$string['chance'] = 'Chance you get it right: about {$a}';
$string['rankdetail'] = 'your {$a->skill} mastery {$a->mastery}, task difficulty {$a->difficulty}';
$string['masterychange'] = '{$a->skill}: mastery from {$a->before} to {$a->after}';

// Teacher task list filter.
$string['filter_all'] = 'All';
$string['filter_todo'] = 'To review';
$string['filter_approved'] = 'Approved';
$string['filter_rejected'] = 'Rejected';
$string['nofiltered'] = 'No task with this status.';
$string['tasksearch'] = 'Search tasks';
$string['filter_allskills'] = 'All skills';
$string['filter_allmodes'] = 'All modes';
$string['filter_allstates'] = 'All tasks';
$string['filter_state_todo'] = 'Not done';
$string['filter_state_done'] = 'Done';
$string['filter_state_correct'] = 'Correct';
$string['filter_state_incorrect'] = 'Incorrect';
$string['filter_apply'] = 'Filter';
$string['filter_clear'] = 'Clear filters';
$string['nomatch'] = 'No task matches the search and filters.';
$string['matchcount'] = '{$a->shown} of {$a->total} tasks';
$string['tutorname'] = 'Tutor';
$string['you'] = 'You';
$string['tutormessage'] = 'Your answer to the tutor';
$string['tutorrestart'] = 'Start a new dialogue';
$string['tutorsend'] = 'Send';
$string['tutorsending'] = 'The tutor is reading your answer…';
$string['tutorfailed'] = 'The tutor could not answer: {$a}';
$string['tutordone'] = 'This dialogue is over. Submit your final answer below, or start a new dialogue.';
$string['tutorstatus_next_step'] = 'Right step';
$string['tutorstatus_hint'] = 'Hint';
$string['tutorstatus_correct'] = 'Right';
$string['tutorstatus_limit_reached'] = 'End of the dialogue';

// Class overview (profile page, teachers).
$string['classoverview'] = 'Class overview';
$string['classoverview_help'] = 'Mastery of each learner on the skills of this course\'s tasks, from the service. A value in a dashed box is a skill the learner has not practised yet (the skill\'s starting mastery); ×n is the number of graded answers. The name opens the learner\'s profile.';
$string['classmean'] = 'Class mean';
$string['nooverview'] = 'The class overview is not available: {$a}';
$string['attemptscount'] = '{$a} graded answer(s)';

// Page layout (Material Design 3 patterns on the theme's tokens).
$string['tab_practice'] = 'Practice';
$string['tab_profile'] = 'My progress';
$string['tab_class'] = 'Class overview';
$string['tab_teacher'] = 'Tasks';
$string['subtitle_practice'] = 'Tasks matched to your level, with a tutor that guides you step by step.';
$string['subtitle_profile'] = 'How well you master each skill, updated after every graded answer.';
$string['subtitle_class'] = 'Mastery of every learner on the skills of this course.';
$string['subtitle_teacher'] = 'Manage course exercises and topics.';
$string['stat_done'] = 'Tasks answered';
$string['stat_correct'] = 'Correct answers';
$string['stat_accuracy'] = 'Accuracy';
$string['stat_graded'] = 'Graded answers';
$string['stat_practised'] = 'Skills practised';
$string['recommended_top'] = 'Best next step';
$string['empty_practice_title'] = 'No tasks yet';
$string['empty_teacher_title'] = 'No generated tasks yet';
$string['whythistask'] = 'Why this task?';
$string['hint_next'] = 'Next hint';
$string['answer_placeholder'] = 'Type your answer, e.g. 42';
$string['tutor_placeholder'] = 'Answer the tutor… (Enter to send, Shift+Enter for a new line)';
$string['correct_title'] = 'Correct!';
$string['incorrect_title'] = 'Not quite';
$string['band_low'] = 'Needs practice';
$string['band_mid'] = 'Improving';
$string['band_high'] = 'Mastered';
$string['band_prior'] = 'Not practised yet: the starting mastery of the skill';
$string['coldstart_title'] = 'Your profile starts with your first answer';
$string['startpractice'] = 'Start practising';
$string['skillsearch'] = 'Find a skill';
$string['learnercount'] = '{$a} learners';
$string['backtoclass'] = 'Back to the class overview';
$string['backtotasks'] = 'Back to the tasks';
$string['edittask_help'] = 'Saving puts the task back to draft: approve it again for learners to see it.';
$string['step1'] = 'Pick a topic and a mode';
$string['step2'] = 'The service groups the class by mastery and prepares tasks for the groups that need them';
$string['step3'] = 'Review the generated tasks: learners see only the approved ones';
$string['reject_confirm_title'] = 'Reject this task?';
$string['reject_confirm'] = 'Learners will not see it, and it cannot be approved again from this page.';

$string['enablegeneration'] = 'Enable AI task generation';
$string['enablegeneration_desc'] = 'Show optional generation and review tools.';
$string['topics'] = 'Practice topics';
$string['topics_help'] = 'Open or close bank exercises for this course. Past attempts are retained.';
$string['topicsaved'] = 'Course exercises updated.';
$string['opentopic'] = 'Open topic';
$string['closetopic'] = 'Close topic';
$string['bankquestion'] = 'What step did you reach? Where are you stuck?';
$string['askhelp'] = 'Ask for help';
$string['via_retrieval'] = 'Reference example ·';
$string['via_method_question'] = 'Method hint ·';
$string['assisted'] = 'With help';
$string['independent'] = 'Independent';
$string['privacy:metadata:attempt:assisted'] = 'Whether the learner received tutoring support.';
$string['privacy:metadata:attempt:helpturns'] = 'Number of support turns.';
$string['privacy:metadata:attempt:hintlevelmax'] = 'Highest hint level reached.';
$string['reviewwrong'] = 'Review a past mistake';
