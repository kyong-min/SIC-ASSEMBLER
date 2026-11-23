'use strict';
const $ = id => document.getElementById(id);
const state = { revision: 0, sampleRequest: 0, samples: [], job: null, busy: false };

function message(text, kind = '') { $('notice').textContent = text; $('notice').className = `notice ${kind}`; }
function setBusy(busy) {
  state.busy = busy;
  $('assemble').disabled = busy;
  $('mode').disabled = busy;
  $('sample').disabled = busy;
}
function placeholder(body, columns, text) {
  const row = document.createElement('tr'), cell = document.createElement('td');
  cell.colSpan = columns; cell.className = 'empty-cell'; cell.textContent = text;
  row.append(cell); body.replaceChildren(row);
}
function tableRows(body, rows) {
  body.replaceChildren(...rows.map(fields => {
    const row = document.createElement('tr');
    for (const value of fields) { const cell = document.createElement('td'); cell.textContent = value; row.append(cell); }
    return row;
  }));
}

function invalidate() {
  state.revision++;
  state.job = null;
  $('anim-panel').hidden = true;
  stopAnim();
  $('assembly-status').textContent = '변환 대기'; $('assembly-status').className = 'status-text';
  placeholder($('listing'), 6, '—');
  $('symbols').replaceChildren();
  $('object-code').textContent = '—';
  $('metadata').replaceChildren(...['시작 주소', '길이', '모드'].map(key => {
    const span = document.createElement('span'); span.textContent = `${key} —`; return span;
  }));
  $('download-object').hidden = true; $('download-object').removeAttribute('href');
  $('assembly-diagnostics').textContent = '소스 또는 모드가 바뀌었습니다. 다시 변환하세요.';
  $('line-count').textContent = `${$('source').value.split('\n').length}줄`;
}

async function api(path, body) {
  const response = await fetch(path, body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || `HTTP ${response.status}`);
  return result;
}

function selectSample() {
  const sample = state.samples.find(item => item.id === $('sample').value);
  if (!sample) return;
  $('source').value = sample.source;
  $('source-name').textContent = `${sample.id}.asm`;
  $('sample-guide').textContent = sample.guide || '';
  invalidate(); message('');
}

async function loadSamples(preferredId) {
  const request = ++state.sampleRequest;
  invalidate(); setBusy(true);
  try {
    const result = await api(`/api/samples?mode=${$('mode').value}`);
    if (request !== state.sampleRequest) return;
    state.samples = result.samples;
    $('sample').replaceChildren(...state.samples.map(sample => {
      const option = document.createElement('option'); option.value = sample.id;
      option.textContent = `${sample.id} · ${sample.title}`; return option;
    }));
    if (preferredId && state.samples.some(s => s.id === preferredId)) $('sample').value = preferredId;
    selectSample();
    await assembleCurrent();
  } catch (error) { message(error.message, 'error'); }
  finally { if (request === state.sampleRequest) setBusy(false); }
}

function renderAssembly(job) {
  state.job = job;
  $('assembly-status').textContent = job.success ? '변환 완료' : '변환 오류';
  $('assembly-status').className = `status-text ${job.success ? 'ok' : 'bad'}`;
  $('metadata').replaceChildren(...[
    ['시작 주소', job.metadata.START],
    ['길이', job.metadata.LENGTH],
    ['모드', job.mode.toUpperCase()]
  ].map(([key, value]) => {
    const span = document.createElement('span'); span.textContent = `${key} `;
    const b = document.createElement('b'); b.textContent = value || '—'; span.append(b); return span;
  }));
  if (job.listing.length) {
    tableRows($('listing'), job.listing.map(row => [row.line, row.address, row.label, row.operation, row.operand, row.objectCode]));
  } else {
    placeholder($('listing'), 6, '출력된 리스팅이 없습니다. 진단을 확인하세요.');
  }
  tableRows($('symbols'), job.symbols.map(row => [row.label, row.address]));
  $('object-code').textContent = job.objectCode || '생성된 목적 코드가 없습니다.';
  $('assembly-diagnostics').textContent = job.stages.map(s => `${s.program}: 종료 코드 ${s.exitCode}`).join('\n') + '\n\n' + (job.diagnostics.join('\n') || '오류 없음');
  $('diagnostic-panel').open = !job.success;
  $('download-object').hidden = !job.success;
  if (job.success) $('download-object').href = `/api/jobs/${job.jobId}/artifacts/object`;
  message(job.success ? '변환 완료' : '변환 실패. 오류 내용을 확인하세요.', job.success ? 'success' : 'error');
  prepareAnim(job);
}

async function assembleCurrent() {
  invalidate();
  const revision = state.revision;
  setBusy(true); message('변환 중');
  try {
    const job = await api('/api/assemble', { mode: $('mode').value, source: $('source').value });
    if (revision === state.revision) renderAssembly(job);
    else message('요청 중 소스가 변경되었습니다. 현재 소스를 다시 변환하세요.');
  } catch (error) {
    if (revision === state.revision) { state.job = null; message(error.message, 'error'); }
  } finally { setBusy(false); }
}

$('assemble').addEventListener('click', assembleCurrent);
$('source').addEventListener('input', () => { $('sample').value = ''; $('sample-guide').textContent = '소스를 수정했습니다. 변환 후 결과를 확인하세요.'; invalidate(); message('변경됨'); });
$('mode').addEventListener('change', () => loadSamples());
$('sample').addEventListener('change', selectSample);
$('asm-file').addEventListener('change', async event => {
  const file = event.target.files[0], revision = state.revision;
  event.target.value = '';
  if (!file) return;
  if (!/\.asm$/i.test(file.name) || file.size > 65536) { message('.asm 파일(최대 64 KiB)을 선택하세요.', 'error'); return; }
  try {
    const source = await file.text();
    if (revision !== state.revision) return;
    $('source').value = source; $('source-name').textContent = file.name;
    $('sample').value = ''; $('sample-guide').textContent = ''; invalidate(); message('');
  } catch (error) { message(`파일을 열지 못했습니다: ${error.message}`, 'error'); }
});

// ─── Assembler process animation ────────────────────────────────────────────

const anim = { job: null, phase: 'pass1', index: -1, playing: false, timer: null };

function stopAnim() {
  clearTimeout(anim.timer); anim.timer = null; anim.playing = false;
  $('anim-play').textContent = '▶ 재생';
}

function getSteps() {
  if (!anim.job) return [];
  return anim.phase === 'pass1' ? (anim.job.pass1Steps || []) : (anim.job.listing || []);
}

function prepareAnim(job) {
  anim.job = job;
  if (!job.success || !job.pass1Steps?.length) { $('anim-panel').hidden = true; return; }
  $('anim-panel').hidden = false;
  switchAnimPhase('pass1');
  $('anim-panel').scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

function switchAnimPhase(phase) {
  stopAnim();
  anim.phase = phase;
  anim.index = -1;
  $('anim-btn-pass1').classList.toggle('anim-phase-active', phase === 'pass1');
  $('anim-btn-pass2').classList.toggle('anim-phase-active', phase === 'pass2');
  $('anim-rows').replaceChildren();
  $('anim-symrows').replaceChildren();
  if (phase === 'pass1') {
    $('anim-thead').innerHTML = '<tr><th>주소</th><th>라벨</th><th>연산</th><th>피연산자</th></tr>';
    $('anim-table-title').textContent = 'Pass 1 · 중간 파일';
    $('anim-sym-title').textContent = '심볼 테이블 (등록 과정)';
  } else {
    $('anim-thead').innerHTML = '<tr><th>줄</th><th>주소</th><th>라벨</th><th>연산</th><th>피연산자</th><th>목적 코드</th></tr>';
    $('anim-table-title').textContent = 'Pass 2 · 리스팅';
    $('anim-sym-title').textContent = '심볼 테이블 (조회 가능)';
    if (anim.job?.symbols?.length) {
      for (const sym of anim.job.symbols) {
        const tr = document.createElement('tr');
        for (const val of [sym.label, sym.address]) { const td = document.createElement('td'); td.textContent = val; tr.append(td); }
        $('anim-symrows').append(tr);
      }
    }
  }
  $('anim-desc').textContent = '재생 버튼을 눌러 어셈블 과정을 단계별로 확인하세요.';
  $('anim-step-label').textContent = '—';
  const total = getSteps().length;
  $('anim-position').textContent = total > 0 ? `0 / ${total}` : '준비됨';
  const hasSteps = total > 0;
  $('anim-play').disabled = !hasSteps;
  $('anim-next').disabled = !hasSteps;
  $('anim-rewind').disabled = !hasSteps;
}

function pass1Desc(step, idx) {
  const steps = anim.job.pass1Steps;
  const op = step.operation.toUpperCase();
  const next = steps[idx + 1];
  const curHex = parseInt(step.address, 16);
  const nextHex = next ? parseInt(next.address, 16) : null;
  const inc = nextHex !== null ? nextHex - curHex : null;

  if (op === 'START') return `LOCCTR 초기화 → ${step.address}H\n프로그램 이름: ${step.label || '(없음)'}`;
  if (op === 'END') return `어셈블 종료\n실행 시작 레이블: ${step.operand || '(없음)'}`;

  const lines = [`현재 주소: ${step.address}H  명령: ${step.operation}${step.operand ? ' ' + step.operand : ''}`];
  if (inc !== null && inc > 0) {
    lines.push(`LOCCTR: ${step.address}H  +${inc}바이트  →  ${next.address}H`);
  } else if (inc === 0) {
    lines.push('LOCCTR 변화 없음');
  }
  if (step.label) lines.push(`라벨 '${step.label}' → 주소 ${step.address}H  심볼 테이블 등록`);
  return lines.join('\n');
}

function pass2Desc(step) {
  const op = step.operation.toUpperCase();
  if (op === 'START') return `어셈블러 지시어 (LOCCTR 설정)\n프로그램 이름: ${step.label || '—'}  시작 주소: ${step.address}H`;
  if (op === 'END') return `어셈블 종료\n목적 코드 E 레코드 작성 완료`;
  if (op === 'RESB' || op === 'RESW') return `예약 영역 — 목적 코드 없음\n주소 ${step.address}H에 ${step.operand}${op === 'RESW' ? '워드(×3바이트)' : '바이트'} 예약`;

  const lines = [`주소: ${step.address}H  명령: ${step.operation}${step.operand ? ' ' + step.operand : ''}`];
  if (step.objectCode) {
    lines.push(`목적 코드 생성: ${step.objectCode}`);
    const rawOp = (step.operand || '').replace(/,X$/i, '').trim();
    const sym = rawOp && anim.job.symbols.find(s => s.label === rawOp);
    if (sym) lines.push(`피연산자 '${sym.label}' 심볼 조회 → 주소 ${sym.address}H`);
  } else {
    lines.push('목적 코드 없음');
  }
  return lines.join('\n');
}

function paintAnimStep() {
  const steps = getSteps();
  const idx = anim.index;
  if (idx < 0 || idx >= steps.length) return;
  const step = steps[idx];
  $('anim-position').textContent = `${idx + 1} / ${steps.length}`;

  const tr = document.createElement('tr');
  tr.classList.add('anim-row-new');

  if (anim.phase === 'pass1') {
    for (const val of [step.address, step.label, step.operation, step.operand]) {
      const td = document.createElement('td'); td.textContent = val; tr.append(td);
    }
    $('anim-step-label').textContent = `${step.address}H  ${step.operation}${step.operand ? '  ' + step.operand : ''}`;
    $('anim-desc').textContent = pass1Desc(step, idx);

    const op = step.operation.toUpperCase();
    const isSymbol = step.label && op !== 'START' && op !== 'END';
    if (isSymbol && anim.job.symbols.find(s => s.label === step.label)) {
      const symTr = document.createElement('tr');
      symTr.classList.add('anim-row-new');
      for (const val of [step.label, step.address]) { const td = document.createElement('td'); td.textContent = val; symTr.append(td); }
      $('anim-symrows').append(symTr);
      setTimeout(() => symTr.classList.remove('anim-row-new'), 1400);
    }
  } else {
    for (const val of [step.line, step.address, step.label, step.operation, step.operand, step.objectCode]) {
      const td = document.createElement('td'); td.textContent = val; tr.append(td);
    }
    $('anim-step-label').textContent = `${step.address}H  ${step.operation}${step.operand ? '  ' + step.operand : ''}`;
    $('anim-desc').textContent = pass2Desc(step);

    const rawOp = (step.operand || '').replace(/,X$/i, '').trim();
    if (rawOp) {
      const symRows = $('anim-symrows').querySelectorAll('tr');
      for (const symRow of symRows) {
        if (symRow.firstChild?.textContent === rawOp) {
          symRow.classList.add('anim-sym-hl');
          setTimeout(() => symRow.classList.remove('anim-sym-hl'), 900);
          break;
        }
      }
    }
  }

  $('anim-rows').append(tr);
  tr.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  setTimeout(() => tr.classList.remove('anim-row-new'), 1400);
}

function advanceAnim() {
  const steps = getSteps();
  if (anim.index + 1 >= steps.length) { stopAnim(); return false; }
  anim.index++;
  paintAnimStep();
  return anim.index + 1 < steps.length;
}

function tickAnim() {
  if (advanceAnim()) anim.timer = setTimeout(tickAnim, Number($('anim-speed').value));
  else stopAnim();
}

$('anim-play').addEventListener('click', () => {
  if (anim.playing) { stopAnim(); return; }
  anim.playing = true;
  $('anim-play').textContent = '⏸ 일시정지';
  anim.timer = setTimeout(tickAnim, Number($('anim-speed').value));
});
$('anim-next').addEventListener('click', () => { stopAnim(); advanceAnim(); });
$('anim-rewind').addEventListener('click', () => { if (anim.job) switchAnimPhase(anim.phase); });
$('anim-btn-pass1').addEventListener('click', () => { if (anim.job) switchAnimPhase('pass1'); });
$('anim-btn-pass2').addEventListener('click', () => { if (anim.job) switchAnimPhase('pass2'); });

// ─── Init ────────────────────────────────────────────────────────────────────

async function initialize() {
  setBusy(true);
  try {
    await loadSamples('01_basic');
  } catch (error) { message(error.message, 'error'); }
  finally { setBusy(false); }
}

initialize();
