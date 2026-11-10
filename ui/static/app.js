'use strict';
const $ = id => document.getElementById(id);
const state = {revision: 0, sampleRequest: 0, samples: [], job: null, run: null, busy: false};
const registerNames = ['A', 'X', 'L', 'PC', 'CC', 'STEPS'];

function message(text, kind = '') { $('notice').textContent = text; $('notice').className = `notice ${kind}`; }
function setBusy(busy) {
  state.busy = busy;
  $('assemble').disabled = busy;
  $('mode').disabled = busy;
  $('sample').disabled = busy;
  updateButtons();
}
function updateButtons() {
  const runnable = state.job?.success && state.job.mode === 'sic';
  $('run').disabled = state.busy || !runnable;
  $('transfer').disabled = state.busy || !runnable;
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
function renderRegisters() {
  $('registers').replaceChildren(...registerNames.map(name => {
    const item = document.createElement('div'); item.className = 'register';
    const label = document.createElement('p'); label.textContent = name;
    const value = document.createElement('strong'); value.id = `register-${name}`;
    const actual = state.run?.registers?.[name]; value.textContent = actual === undefined ? '—' : String(actual);
    item.append(label, value); return item;
  }));
}
function clearRun() {
  state.run = null; renderRegisters();
  placeholder($('memory'), 3, 'Run 완료 후 메모리를 확인하세요.');
  $('memory-error').textContent = '';
  $('run-diagnostics').textContent = '아직 실행하지 않았습니다.';
  $('device-output').textContent = '—'; $('device-hex').textContent = '—';
}
function describeObject() {
  const job = state.job;
  $('run-object').textContent = job?.success ? `${job.mode === 'sic' ? 'SIC · p2.obj' : 'SIC/XE · xe.obj'} / ${job.jobId.slice(0, 8)}` : '목적 파일을 먼저 생성하세요.';
  $('execution-note').textContent = job?.mode === 'sicxe'
    ? 'SIC/XE는 어셈블만 지원합니다. 현재 실행기는 기본 SIC 전용입니다.'
    : job?.success ? '방금 생성한 목적 파일이 연결되었습니다. Run으로 초기 상태부터 실행하세요.'
    : '어셈블러 탭에서 기본 SIC 소스를 변환하면 자동으로 연결됩니다.';
}
function invalidate() {
  state.revision++;
  state.job = null; clearRun(); describeObject(); updateButtons();
  $('assembly-status').textContent = '변환 대기'; $('assembly-status').className = 'status-chip';
  placeholder($('listing'), 6, '변환하면 실제 리스팅이 표시됩니다.');
  $('symbols').replaceChildren();
  $('object-code').textContent = 'H / T / E 레코드가 여기에 표시됩니다.';
  $('metadata').replaceChildren(...['START', 'LENGTH', 'MODE'].map(key => {const span = document.createElement('span'); span.textContent = `${key} —`; return span;}));
  $('download-object').hidden = true; $('download-object').removeAttribute('href');
  $('assembly-diagnostics').textContent = '소스 또는 모드가 바뀌었습니다. 다시 변환하세요.';
  $('transfer-note').textContent = '성공한 기본 SIC 결과를 에뮬레이터에서 실행할 수 있습니다.';
  $('line-count').textContent = `${$('source').value.split('\n').length} lines`;
}
async function api(path, body) {
  const response = await fetch(path, body === undefined ? {} : {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || `HTTP ${response.status}`);
  return result;
}
function selectSample() {
  const sample = state.samples.find(item => item.id === $('sample').value);
  if (!sample) return;
  $('source').value = sample.source;
  $('source-name').textContent = `${sample.id}.asm`;
  $('memory-start').value = sample.memoryStart; $('memory-length').value = sample.memoryLength;
  invalidate(); message('샘플을 확인한 뒤 변환하세요.');
}
async function loadSamples() {
  const request = ++state.sampleRequest;
  invalidate(); setBusy(true);
  $('mode-note').textContent = $('mode').value === 'sicxe'
    ? 'SIC/XE: 형식 1~4와 M 레코드를 지원합니다. SIC/XE 목적 파일 실행 및 Step은 미지원입니다.'
    : 'SIC: PASS 1 → PASS 2 → H/T/E 목적 파일. 라벨 없는 명령 앞의 공백을 유지하세요.';
  try {
    const result = await api(`/api/samples?mode=${$('mode').value}`);
    if (request !== state.sampleRequest) return;
    state.samples = result.samples;
    $('sample').replaceChildren(...state.samples.map(sample => { const option = document.createElement('option'); option.value = sample.id; option.textContent = `${sample.id} · ${sample.title}`; return option; }));
    selectSample();
  } catch (error) { message(error.message, 'error'); }
  finally { if (request === state.sampleRequest) setBusy(false); }
}
function showTab(name) {
  for (const tab of ['assembler', 'emulator']) {
    const active = name === tab;
    $(`${tab}-tab`).setAttribute('aria-selected', String(active));
    $(`${tab}-tab`).tabIndex = active ? 0 : -1;
    $(`${tab}-panel`).hidden = !active;
  }
}
function renderAssembly(job) {
  state.job = job; clearRun(); describeObject(); updateButtons();
  $('assembly-status').textContent = job.success ? '변환 완료' : '변환 오류';
  $('assembly-status').className = `status-chip ${job.success ? 'ok' : 'bad'}`;
  $('metadata').replaceChildren(...[['START', job.metadata.START], ['LENGTH', job.metadata.LENGTH], ['MODE', job.mode.toUpperCase()]].map(([key, value]) => { const span = document.createElement('span'); span.textContent = `${key} `; const b = document.createElement('b'); b.textContent = value || '—'; span.append(b); return span; }));
  if (job.listing.length) tableRows($('listing'), job.listing.map(row => [row.line, row.address, row.label, row.operation, row.operand, row.objectCode]));
  else placeholder($('listing'), 6, '출력된 리스팅이 없습니다. 진단을 확인하세요.');
  tableRows($('symbols'), job.symbols.map(row => [row.label, row.address]));
  $('object-code').textContent = job.objectCode || '생성된 목적 코드가 없습니다.';
  $('assembly-diagnostics').textContent = job.stages.map(stage => `${stage.program}: 종료 코드 ${stage.exitCode}`).join('\n') + '\n\n' + (job.diagnostics.join('\n') || '오류 없음');
  $('diagnostic-panel').open = !job.success;
  $('download-object').hidden = !job.success;
  if (job.success) $('download-object').href = `/api/jobs/${job.jobId}/artifacts/object`;
  $('transfer-note').textContent = job.mode === 'sicxe' ? 'SIC/XE 목적 파일은 기본 SIC 에뮬레이터에서 실행할 수 없습니다.' : job.success ? '기본 SIC 목적 파일이 에뮬레이터에 연결되었습니다.' : '오류를 수정하고 다시 변환하세요.';
  message(job.success ? '변환 완료. 리스팅과 목적 코드를 확인하세요.' : '변환에 실패했습니다. 아래 CLI 진단을 확인하세요.', job.success ? 'success' : 'error');
}
$('assemble').addEventListener('click', async () => {
  invalidate();
  const revision = state.revision;
  setBusy(true); message('C 어셈블러로 변환 중입니다…');
  try {
    const job = await api('/api/assemble', {mode: $('mode').value, source: $('source').value});
    if (revision === state.revision) renderAssembly(job);
    else message('요청 중 소스가 변경되었습니다. 현재 소스를 다시 변환하세요.');
  } catch (error) { if (revision === state.revision) {state.job = null; clearRun(); describeObject(); message(error.message, 'error');} }
  finally { setBusy(false); }
});
function renderMemory() {
  if (!state.run?.memoryHex) return;
  const rawStart = $('memory-start').value.trim(), rawLength = $('memory-length').value.trim();
  const start = parseInt(rawStart, 16), length = parseInt(rawLength, 16);
  if (!/^[0-9a-f]{1,4}$/i.test(rawStart) || !/^[0-9a-f]{1,3}$/i.test(rawLength) || start >= 32768 || length < 1 || length > 256 || start + length > 32768) {
    $('memory-error').textContent = '주소는 0000~7FFF, 길이는 1~100(HEX), 범위 끝은 8000 이하여야 합니다.'; return;
  }
  $('memory-error').textContent = '';
  const rows = [];
  for (let offset = 0; offset < length; offset += 16) {
    const address = start + offset;
    const hex = state.run.memoryHex.slice(address * 2, Math.min(address + 16, start + length) * 2);
    const bytes = hex.match(/../g) || [];
    rows.push([address.toString(16).toUpperCase().padStart(4, '0'), bytes.join(' '), bytes.map(byte => {const value = parseInt(byte, 16); return value >= 32 && value <= 126 ? String.fromCharCode(value) : '.';}).join('')]);
  }
  tableRows($('memory'), rows);
}
$('run').addEventListener('click', async () => {
  const job = state.job, revision = state.revision;
  if (!job?.success || job.mode !== 'sic') return;
  const stepLimit = Number($('step-limit').value);
  if (!Number.isInteger(stepLimit) || stepLimit < 1 || stepLimit > 100000) {message('명령 수 한도는 1~100000 사이의 정수여야 합니다.', 'error'); return;}
  setBusy(true); clearRun(); message('기본 SIC 목적 파일 실행 중입니다…');
  try {
    const result = await api('/api/run', {jobId: job.jobId, stepLimit, stdin: $('stdin').value});
    if (revision !== state.revision) return;
    state.run = result; renderRegisters(); renderMemory();
    $('run-diagnostics').textContent = result.success ? `정상 종료 · ${result.registers.STEPS} instructions\n초기 L=FFFFFF → 최상위 RSUB 반환\nRun ID: ${result.runId.slice(0, 8)}` : `실행 오류 · 종료 코드 ${result.exitCode}\n${result.diagnostics}\n중간 레지스터·메모리는 제공되지 않습니다.`;
    $('device-output').textContent = result.deviceOutput || '(출력 없음)'; $('device-hex').textContent = result.deviceHex || '—';
    message(result.success ? '실행 완료. 실제 최종 레지스터와 메모리를 확인하세요.' : `실행 오류: ${result.diagnostics}`, result.success ? 'success' : 'error');
  } catch (error) { if (revision === state.revision) {$('run-diagnostics').textContent = error.message; message(error.message, 'error');} }
  finally { setBusy(false); }
});
$('source').addEventListener('input', () => {invalidate(); message('소스가 변경되었습니다. 다시 변환하세요.');});
$('mode').addEventListener('change', loadSamples);
$('sample').addEventListener('change', selectSample);
$('view-memory').addEventListener('click', renderMemory);
$('asm-file').addEventListener('change', async event => {
  const file = event.target.files[0], revision = state.revision;
  event.target.value = '';
  if (!file) return;
  if (!/\.asm$/i.test(file.name) || file.size > 65536) {message('.asm 파일(최대 64 KiB)을 선택하세요.', 'error'); return;}
  try {
    const source = await file.text();
    if (revision !== state.revision) return;
    $('source').value = source; $('source-name').textContent = file.name;
    $('sample').value = ''; invalidate(); message(`${file.name} 파일을 열었습니다. 모드를 확인하고 변환하세요.`);
  } catch (error) {message(`파일을 열지 못했습니다: ${error.message}`, 'error');}
});
for (const name of ['assembler', 'emulator']) {
  $(`${name}-tab`).addEventListener('click', () => showTab(name));
  $(`${name}-tab`).addEventListener('keydown', event => {if (['ArrowLeft', 'ArrowRight'].includes(event.key)) {event.preventDefault(); const next = name === 'assembler' ? 'emulator' : 'assembler'; showTab(next); $(`${next}-tab`).focus();}});
}
$('transfer').addEventListener('click', () => {showTab('emulator'); $('run').focus();});
renderRegisters();
loadSamples();
