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
$string['generate_nooffered'] = 'Tasks cannot be generated now: no topic of the corpus has exercises the service grades on its own.';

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
$string['skilltag_help'] = 'The topics a round serves the whole class on: they have exercises in the corpus that the service grades on its own, and the generator reaches at least one level. Groups at a level the AI reaches get new tasks, the others get bank exercises, so no learner is left without tasks. By area; type a topic name (with or without diacritics) or a skill code, such as Percent-Of. Each topic shows its bank exercises, the levels the AI generates and the tasks the class already has.';
$string['skilltag_choose'] = 'Choose a topic';
$string['count_help'] = 'The service picks the levels from the class data. For each learner it counts the unseen tasks of the class pool whose predicted success lies in the zone of proximal development (ZPD). The learners short of them are cut into at most three groups by mastery; each group has a target difficulty d* (predicted success 0.7). The service generates this many tasks for each group whose d* the measured difficulty curve of the generator reaches (within 0.10), and only from a source exercise near that level; the bank serves the other groups. The first round adds the auto-graded bank exercises of the skill to the class pool.';
$string['roundrunning'] = 'Planning the class round and generating for the groups that need tasks (about 30–60 seconds per task)… Do not reload the page.';
$string['roundsummary'] = 'Generation round: {$a->lacking}/{$a->size} learners lacked tasks at their level. The class pool holds {$a->bank} bank exercises; {$a->new} new task(s) generated, {$a->review} need editing before approval.';
$string['roundgroup_generate'] = 'Group of {$a->learners} (d* = {$a->dstar}): {$a->count} task(s) requested at level {$a->level}.';
$string['roundgroup_bank'] = 'Group of {$a->learners} (d* = {$a->dstar}): the generator does not reach this difficulty; the bank serves it.';
$string['roundgroup_nobank'] = 'Group of {$a->learners} (d* = {$a->dstar}): the skill has no auto-graded bank exercise, so {$a->count} task(s) are requested at the nearest level ({$a->level}).';
$string['roundgroup_nocurve'] = 'Group of {$a->learners} (d* = {$a->dstar}): the difficulty curve of the generator has not been measured; the bank serves it.';
$string['roundgroup_nosource'] = 'Group of {$a->learners} (d* = {$a->dstar}): the skill has neither an auto-graded bank exercise nor a reference exercise near a level the generator reaches, so no task can be prepared for it; add tasks by hand.';
$string['bankpoolinfo'] = 'The class pool also holds {$a} bank exercise(s) (with an answer key, no review needed); learners see them on the practice page. See and hide them one by one under "Bank".';
$string['bankview_help'] = 'Bank exercises come from Khan Academy and GSM8K with their answer key, so they need no review. A hidden exercise is not shown to this class, and the system leaves it out when it groups learners and recommends tasks. "Show again" puts it back; other courses are not affected.';
$string['source_bank'] = 'Bank';
$string['level1'] = '1 (very easy)';
$string['level2'] = '2 (easy)';
$string['level3'] = '3 (medium)';
$string['level4'] = '4 (hard)';
$string['level5'] = '5 (very hard)';
$string['count'] = 'Tasks per group';
$string['count_invalid'] = 'Choose 1 to 10 tasks per group.';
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
$string['review_hide'] = 'Hide from class';
$string['review_show'] = 'Show again';
$string['review_delete'] = 'Delete';
$string['review_approve_done'] = 'Task approved: learners can now practise it.';
$string['review_reject_done'] = 'Task rejected.';
$string['review_hide_done'] = 'Exercise hidden: learners of this class no longer see it.';
$string['review_show_done'] = 'Exercise shown to learners again.';
$string['review_delete_done'] = 'Task deleted.';
$string['review_edit_done'] = 'Task saved as draft. Approve it to give it to learners.';

// Statuses.
$string['status_draft'] = 'Draft';
$string['status_needs_review'] = 'Needs review';
$string['status_approved'] = 'Approved';
$string['status_rejected'] = 'Rejected';
$string['status_hidden'] = 'Hidden';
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
$string['filter_bank'] = 'Bank';
$string['nofiltered'] = 'No task with this status.';
$string['nobank'] = 'The class has no bank exercise yet. A skill\'s bank exercises join the class pool when a generation round runs for that skill.';
$string['tasksearch'] = 'Search tasks';
$string['filter_allskills'] = 'All topics';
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
$string['delete_confirm_title'] = 'Delete this task?';
$string['delete_confirm'] = 'The task is removed from Moodle and the service for good. Only a task no learner has answered can be deleted.';
$string['delete_answered'] = 'Learners have answered this task, so it cannot be deleted (their history and mastery rest on it). Reject it if it should not be given any more.';
$string['topic_search'] = 'Search topics: percent, equation, matrix…';
$string['topic_showall'] = 'Show the topics';
$string['topic_count'] = '{$a} topics';
$string['topic_none'] = 'No topic matches "{$a}".';
$string['topic_bank'] = '{$a} bank exercises';
$string['topic_levels'] = 'AI generates level {$a}';
$string['topic_nolevels'] = 'AI cannot generate yet';
$string['topic_pool'] = 'Class has {$a} tasks';
$string['topic_hint_both'] = 'Round: groups at a level the AI reaches get new tasks; the others use bank exercises.';
$string['topic_hint_bank'] = 'The service has no measured generator curve, so nothing is generated: a round only adds bank exercises to the class pool.';
$string['topic_gone'] = 'This topic is no longer in the corpus of the service. Choose again.';
$string['topic_notoffered'] = 'This topic is not offered: the corpus has no auto-graded exercise of it, or the generator reaches no level, so a round would not serve the whole class. Choose another topic.';

$string['task_gone'] = 'This task is no longer given: the teacher hid, rejected or deleted it. An answer, if any, was not sent.';

$string['task_missing'] = 'This task is no longer in the list; it may have been deleted in another tab.';

$string['topic_required'] = 'Choose a topic.';

// Topics: the areas, then the name of each skill of the corpus (classes/skills.php).
$string['skillarea_number'] = 'Numbers and operations';
$string['skillarea_fraction'] = 'Fractions, decimals, percents and ratios';
$string['skillarea_algebra'] = 'Expressions, equations and inequalities';
$string['skillarea_functions'] = 'Functions and graphs';
$string['skillarea_geometry'] = 'Geometry and measurement';
$string['skillarea_trig'] = 'Trigonometry';
$string['skillarea_stats'] = 'Statistics, probability and counting';
$string['skillarea_matrix'] = 'Matrices and vectors';
$string['skillarea_chemistry'] = 'Chemistry';
$string['skillarea_other'] = 'Other';
$string['skill:Absolute-Value'] = 'Absolute value';
$string['skill:Addition-and-Subtraction-Integers'] = 'Adding and subtracting integers';
$string['skill:Addition-Whole-Numbers'] = 'Adding whole numbers';
$string['skill:Divisibility-Rules'] = 'Divisibility rules';
$string['skill:Division-Whole-Numbers'] = 'Dividing whole numbers';
$string['skill:Expanded-Standard-and-Word-Notation'] = 'Expanded, standard and word notation';
$string['skill:Exponents'] = 'Exponents';
$string['skill:Greatest-Common-Factor'] = 'Greatest common factor';
$string['skill:junyi:addition-subtraction'] = 'Addition and subtraction';
$string['skill:junyi:complex-numbers'] = 'Complex numbers';
$string['skill:junyi:exponents-radicals'] = 'Exponents and radicals';
$string['skill:junyi:multiplication-division'] = 'Multiplication and division';
$string['skill:khan:comparing_whole_numbers'] = 'Comparing whole numbers';
$string['skill:khan:comparing_whole_numbers_2'] = 'Comparing whole numbers (set 2)';
$string['skill:khan:cube_roots_2'] = 'Cube roots';
$string['skill:khan:logarithms_1.5'] = 'Logarithms';
$string['skill:Least-Common-Multiple'] = 'Least common multiple';
$string['skill:Multiplication-and-Division-Integers'] = 'Multiplying and dividing integers';
$string['skill:Multiplication-Whole-Numbers'] = 'Multiplying whole numbers';
$string['skill:Order-of-Operations-All'] = 'Order of operations';
$string['skill:Order-of-Operations-positive-reals'] = 'Order of operations with positive reals';
$string['skill:Prime-Factor'] = 'Prime factorisation';
$string['skill:Prime-Number'] = 'Prime numbers';
$string['skill:Rounding'] = 'Rounding';
$string['skill:Scientific-Notation'] = 'Scientific notation';
$string['skill:Square-Root'] = 'Square roots';
$string['skill:Subtraction-Whole-Numbers'] = 'Subtracting whole numbers';
$string['skill:Addition-and-Subtraction-Fractions'] = 'Adding and subtracting fractions';
$string['skill:Addition-and-Subtraction-Positive-Decimals'] = 'Adding and subtracting positive decimals';
$string['skill:Conversion-of-Fraction-Decimals-Percents'] = 'Converting fractions, decimals and percents';
$string['skill:Division-Fractions'] = 'Dividing fractions';
$string['skill:Equivalent-Fractions'] = 'Equivalent fractions';
$string['skill:Finding-Percents'] = 'Finding percents';
$string['skill:Fraction-Of'] = 'Fraction of a number';
$string['skill:junyi:decimals'] = 'Decimals';
$string['skill:junyi:fractions'] = 'Fractions';
$string['skill:junyi:rates-and-ratios'] = 'Rates and ratios';
$string['skill:Multiplication-and-Division-Positive-Decimals'] = 'Multiplying and dividing positive decimals';
$string['skill:Multiplication-Fractions'] = 'Multiplying fractions';
$string['skill:Ordering-Fractions'] = 'Ordering fractions';
$string['skill:Ordering-Positive-Decimals'] = 'Ordering positive decimals';
$string['skill:Percent-Discount'] = 'Percent discount';
$string['skill:Percent-Increase-or-Decrease'] = 'Percent increase or decrease';
$string['skill:Percent-Of'] = 'Percent of a number';
$string['skill:Proportion'] = 'Proportions';
$string['skill:Unit-Rate'] = 'Unit rate';
$string['skill:Algebraic-Simplification'] = 'Simplifying algebraic expressions';
$string['skill:Choose-an-Equation-from-Given-Information'] = 'Choosing an equation from given information';
$string['skill:Combining-Like-Terms'] = 'Combining like terms';
$string['skill:Distributive-Property'] = 'Distributive property';
$string['skill:Equation-Solving-More-Than-Two-Steps'] = 'Solving equations in more than two steps';
$string['skill:Equation-Solving-Two-or-Fewer-Steps'] = 'Solving equations in two steps or fewer';
$string['skill:Factoring-Polynomials-Standard'] = 'Factoring polynomials';
$string['skill:junyi:linear-equations-and-inequalitie'] = 'Linear equations and inequalities';
$string['skill:junyi:polynomials'] = 'Polynomials';
$string['skill:junyi:quadtratics'] = 'Quadratics';
$string['skill:junyi:sequence_and_series'] = 'Sequences and series';
$string['skill:junyi:solving-linear-equations-and-inequalities'] = 'Solving linear equations and inequalities';
$string['skill:junyi:systems-of-eq-and-ineq'] = 'Systems of equations and inequalities';
$string['skill:khan:adding_and_subtracting_rational_expressions'] = 'Adding and subtracting rational expressions';
$string['skill:khan:adding_and_subtracting_rational_expressions_0.5'] = 'Adding and subtracting rational expressions (set 0.5)';
$string['skill:khan:adding_and_subtracting_rational_expressions_1.5'] = 'Adding and subtracting rational expressions (set 1.5)';
$string['skill:khan:adding_and_subtracting_rational_expressions_2'] = 'Adding and subtracting rational expressions (set 2)';
$string['skill:khan:completing_the_square_in_quadratic_expressions'] = 'Completing the square';
$string['skill:khan:extraneous_solutions'] = 'Extraneous solutions';
$string['skill:khan:multiplying_and_dividing_rational_expressions_1'] = 'Multiplying and dividing rational expressions (set 1)';
$string['skill:khan:multiplying_and_dividing_rational_expressions_2'] = 'Multiplying and dividing rational expressions (set 2)';
$string['skill:khan:multiplying_and_dividing_rational_expressions_3'] = 'Multiplying and dividing rational expressions (set 3)';
$string['skill:khan:multiplying_polynomials_0.5'] = 'Multiplying polynomials (set 0.5)';
$string['skill:khan:partial_fraction_expansion_1'] = 'Partial fraction expansion';
$string['skill:khan:simplifying_rational_expressions_2'] = 'Simplifying rational expressions';
$string['skill:khan:solving_rational_equations_2'] = 'Solving rational equations';
$string['skill:Linear-Equations'] = 'Linear equations';
$string['skill:Multiplying-non-Monomial-Polynomials'] = 'Multiplying non-monomial polynomials';
$string['skill:Pattern-Finding'] = 'Finding patterns';
$string['skill:Picking-Expressions-From-Choices'] = 'Picking an expression from choices';
$string['skill:Polynomial-Factors'] = 'Polynomial factors';
$string['skill:Quadratic-Formula-to-Solve-Quadratic-Equation'] = 'Solving quadratic equations with the formula';
$string['skill:Recognize-Linear-Pattern'] = 'Recognising linear patterns';
$string['skill:Simplifying-Expressions-positive-exponents'] = 'Simplifying expressions with positive exponents';
$string['skill:Solving-for-a-variable'] = 'Solving for a variable';
$string['skill:Solving-Inequalities'] = 'Solving inequalities';
$string['skill:Solving-Systems-of-Linear-Equations'] = 'Solving systems of linear equations';
$string['skill:Substitution'] = 'Substitution';
$string['skill:Composition-of-Function-Adding'] = 'Composing and adding functions';
$string['skill:Finding-Slope-From-Equation'] = 'Finding the slope from an equation';
$string['skill:Finding-Slope-from-Ordered-Pairs'] = 'Finding the slope from two points';
$string['skill:Finding-y-intercept-from-Linear-Equation'] = 'Finding the y-intercept from an equation';
$string['skill:Intercept'] = 'Intercepts';
$string['skill:junyi:algebra-functions'] = 'Functions';
$string['skill:junyi:conic-sections'] = 'Conic sections';
$string['skill:khan:decasteljau'] = 'Bézier curves (de Casteljau)';
$string['skill:Midpoint'] = 'Midpoint';
$string['skill:Parallel-and-Perpendicular-Lines'] = 'Parallel and perpendicular lines';
$string['skill:Write-Linear-Equation-from-Ordered-Pairs'] = 'Writing a linear equation from two points';
$string['skill:Area-Circle'] = 'Area of a circle';
$string['skill:Area-Irregular-Figure'] = 'Area of irregular figures';
$string['skill:Area-Parallelogram'] = 'Area of a parallelogram';
$string['skill:Area-Rectangle'] = 'Area of a rectangle';
$string['skill:Calculations-with-Similar-Figures'] = 'Calculations with similar figures';
$string['skill:Circumference'] = 'Circumference';
$string['skill:Complementary-and-Supplementary-Angles'] = 'Complementary and supplementary angles';
$string['skill:junyi:area-perimeter-and-volume'] = 'Area, perimeter and volume';
$string['skill:junyi:circle-properties'] = 'Circle properties';
$string['skill:junyi:pythagorean-theorem'] = 'Pythagorean theorem';
$string['skill:junyi:segments-and-angles'] = 'Segments and angles';
$string['skill:Perimeter-of-a-Polygon'] = 'Perimeter of a polygon';
$string['skill:Properties-and-Classification-Circle'] = 'Parts and properties of a circle';
$string['skill:Volume-Prism'] = 'Volume of a prism';
$string['skill:Volume-Rectangular-Prism'] = 'Volume of a rectangular prism';
$string['skill:junyi:trigonometry'] = 'Trigonometry';
$string['skill:khan:pythagorean_identities'] = 'Pythagorean identities';
$string['skill:khan:reciprocal_trig_funcs'] = 'Reciprocal trig functions';
$string['skill:khan:trig_addition_identities'] = 'Trig addition identities';
$string['skill:Counting-Methods'] = 'Counting methods';
$string['skill:junyi:probability'] = 'Probability';
$string['skill:junyi:statistics'] = 'Statistics';
$string['skill:khan:expected_value'] = 'Expected value';
$string['skill:Mean'] = 'Mean';
$string['skill:Median'] = 'Median';
$string['skill:Mode'] = 'Mode';
$string['skill:Probability-of-a-Single-Event'] = 'Probability of a single event';
$string['skill:Probability-of-Two-Distinct-Events'] = 'Probability of two events';
$string['skill:junyi:vectors-matrix'] = 'Vectors and matrices';
$string['skill:khan:defined_and_undefined_matrix_operations'] = 'Defined and undefined matrix operations';
$string['skill:khan:matrix_addition_and_subtraction'] = 'Matrix addition and subtraction';
$string['skill:khan:matrix_determinant_2x2'] = 'Determinant of a 2×2 matrix';
$string['skill:khan:matrix_determinant_3x3'] = 'Determinant of a 3×3 matrix';
$string['skill:khan:matrix_dimensions'] = 'Matrix dimensions';
$string['skill:khan:matrix_inverse_2x2'] = 'Inverse of a 2×2 matrix';
$string['skill:khan:matrix_inverse_3x3'] = 'Inverse of a 3×3 matrix';
$string['skill:khan:multiplying_a_matrix_by_a_matrix'] = 'Multiplying two matrices';
$string['skill:khan:multiplying_a_matrix_by_a_vector'] = 'Multiplying a matrix by a vector';
$string['skill:khan:scalar_matrix_multiplication'] = 'Scalar multiplication of a matrix';
$string['skill:khan:balancing_chemical_equations'] = 'Balancing chemical equations';
$string['skill:khan:ideal_stoichiometry'] = 'Stoichiometry';
$string['skill:khan:limiting_reagent_stoichiometry'] = 'Limiting reagent';
$string['skill:junyi:logical-reasoning'] = 'Logical reasoning';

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
$string['referenceexamples'] = 'Reference examples';
$string['openedtopics'] = 'Open topics';
