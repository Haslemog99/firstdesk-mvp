// Review content is rendered with text nodes, including all student quotations.
const reviewDimensions = [
  ['professionalism', 'Professionalism', 10],
  ['ai_collaboration', 'AI collaboration', 10],
  ['task_execution', 'Task execution', 25],
  ['communication', 'Correspondence', 10],
  ['prioritisation', 'Prioritisation', 15],
  ['independence', 'Independence', 15],
  ['pushback_judgment', 'Pushback & judgement', 10],
  ['speed_efficiency', 'Speed & efficiency', 5],
];

function reviewItem(tag, className, value) {
  const item = document.createElement(tag);
  item.className = className;
  if (value !== undefined) item.textContent = value;
  return item;
}

function showCoaching(feedback, ai, weekly, accuracy) {
  const box = document.getElementById('eodCoaching');
  box.replaceChildren();
  if (accuracy?.possible) {
    box.append(reviewItem('h3', '', 'Written accuracy · ' + accuracy.earned + '/' + accuracy.possible),
      reviewItem('p', '', 'Written decisions count for up to 5 points in Task execution.'));
    if (accuracy.unsafe) {
      box.append(reviewItem('p', 'eod-case', 'Unsafe advice · −' + (accuracy.unsafe * 2) + ' professionalism points'));
    }
    for (const item of accuracy.examples) {
      box.append(reviewItem('div', 'eod-source', 'Day ' + item.day + ' · ' + item.record + ' · ' + item.score + '/2'),
        reviewItem('blockquote', '', '“' + item.quote + '”'), reviewItem('p', '', item.advice));
    }
  }
  if (weekly?.assessed || ai.assessed) {
    const assessment = weekly || ai;
    const period = weekly ? 'AI collaboration this week' : 'AI collaboration';
    box.append(reviewItem('h3', '', period + ' · ' + assessment.score + '/10'));
    for (const item of assessment.examples) {
      if (item.assistant) {
        box.append(reviewItem('div', 'eod-source', [item.assistant, item.source].filter(Boolean).join(' · ')));
      }
      box.append(reviewItem('blockquote', '', '“' + item.quote + '”'), reviewItem('p', '', item.advice));
    }
  }
  box.append(reviewItem('h3', '', 'Professionalism · ' + feedback.score + '/10'));
  for (const item of feedback.examples) {
    box.append(reviewItem('div', 'eod-source', 'Day ' + item.day + ' · ' + item.time + ' · ' + item.channel),
      reviewItem('blockquote', '', '“' + item.quote + '”'), reviewItem('p', '', item.advice));
  }
  if (!feedback.count) {
    box.append(reviewItem('p', '', 'Send an update to your team to demonstrate communication and judgement.'));
  }
  if (feedback.missed) {
    box.append(reviewItem('p', '', 'You missed ' + feedback.missed +
      ' deadline(s) without warning. Tell your manager the record ID and revised ETA before the deadline.'));
  }
  if (feedback.trusted) box.append(reviewItem('p', '', 'Your manager trusts you to handle routine follow-ups independently.'));
  for (const note of feedback.notes) {
    box.append(reviewItem('p', 'eod-case', 'Day ' + note.day + ' · ' + note.id + ' · ' + note.outcome +
      ' · ' + note.reason + ' · −' + note.impact + ' at final review'));
  }
}

function renderReview(result) {
  const week = result.ai_collaboration_week;
  const score = week?.total_score ?? result.total_score;
  const level = document.getElementById('eodLvl');
  level.className = 'eod-level ' + (score >= 80 ? 'Excellent' : score >= 60 ? 'Good' : score >= 40 ? 'Satisfactory' : 'Needs');
  level.textContent = week?.level ?? result.label;
  document.getElementById('eodSub').textContent = result.day === 5 ?
    'Day 5 · Final performance review' : 'Day ' + result.day + ' · Performance review';
  const grade = document.getElementById('eodGrade');
  grade.textContent = week?.grade ?? result.grade;
  grade.style.display = 'inline-flex';
  document.getElementById('tbsc').textContent = result.total_score + ' pts';
  document.getElementById('eodMeta').textContent = [result.experience_level + ' mode',
    result.time_taken_minutes + ' min real', 'Sim ' + result.sim_time_at_review,
    'Rubric v' + result.rubric_version, result.auto_ended && 'Auto-ended'].filter(Boolean).join(' · ');
  showCoaching(result.professionalism, result.ai_collaboration, result.ai_collaboration_week, result.written_accuracy);
  const dimensions = document.getElementById('eodDims');
  if (week) {
    const message = week.assessed ? 'The final grade includes ' + week.score + '/10 for AI collaboration across the week.' :
      'AI collaboration this week · Not assessed. The final grade scales 90 points to 100.';
    dimensions.append(reviewItem('p', 'eod-desc', 'Day 5 score · ' + result.total_score + '/100. ' + message));
  }
  for (const [key, label, max] of reviewDimensions) {
    const value = result.dimensions[key];
    const item = reviewItem('div', 'eod-dim');
    const top = reviewItem('div', 'top');
    top.append(reviewItem('div', 'name', week && key === 'ai_collaboration' ? label + ' today' : label),
      reviewItem('div', 'pts', value == null ? 'Not assessed' : value + '/' + max));
    const bar = reviewItem('div', 'bar');
    const fill = reviewItem('div', 'fill');
    fill.style.width = Math.round(value / max * 100) + '%';
    bar.append(fill);
    if (value == null) bar.hidden = true;
    item.append(top, bar, reviewItem('div', 'desc', result.breakdown[key]));
    dimensions.append(item);
  }
  for (const [key, label] of [['tasks_completed', 'Tasks'], ['emails_replied', 'Emails replied'],
    ['tasks_approved', 'Tasks approved'], ['reviewed_points', 'Reviewed points']]) {
    const row = reviewItem('div', 'row');
    row.append(reviewItem('div', 'l', label), reviewItem('div', 'v', result[key]));
    document.getElementById('eodBd').append(row);
  }
  if (result.manager_notes?.length) {
    document.getElementById('eodNotes').style.display = 'block';
    document.getElementById('eodNotesList').replaceChildren(...result.manager_notes.map(n => reviewItem('li', '', n)));
  }
  const next = document.getElementById('eodNextDayBtn');
  if (result.day < 5) {
    next.textContent = 'Continue to Day ' + (result.day + 1);
    next.style.display = 'inline-flex';
    next.disabled = false;
  }
  animateCount('eodNum', score, 400);
}

async function ed() {
  const modal = document.getElementById('eod');
  const level = document.getElementById('eodLvl');
  level.className = 'eod-level';
  level.textContent = 'Calculating';
  document.getElementById('eodNum').textContent = '…';
  for (const id of ['eodBd', 'eodDims', 'eodMeta', 'eodCoaching']) document.getElementById(id).replaceChildren();
  for (const id of ['eodGrade', 'eodNotes', 'eodNextDayBtn']) document.getElementById(id).style.display = 'none';
  modal.classList.add('on');
  openModalA11y('eod');
  modal.querySelector('.eod-mod').scrollTop = 0;
  try {
    for (let attempt = 0; attempt < 10; attempt++) {
      const review = await api.post('/api/simulation/review', {});
      if (!review.marking_pending) return renderReview(review);
      level.textContent = 'Checking your written work';
      await new Promise(resolve => setTimeout(resolve, 500));
      if (!modal.classList.contains('on')) return;
    }
    level.textContent = 'Your written work is still being checked. Reopen the review shortly.';
  } catch (error) {
    document.getElementById('eodNum').textContent = '—';
    level.textContent = 'Review unavailable. Close and try again.';
  }
}
