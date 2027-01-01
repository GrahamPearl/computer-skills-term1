import { getState, saveState } from '../state.js';
import { writeFile, listSaveTargets } from '../vfs.js';
import { quickSaveToOneDrive } from './onedrive.js';
import { toast, openApp, registerRefreshHook } from './utilities.js';

function escapeHtml(str) {
  return String(str || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

function getPrinters() {
  const s = getState();
  const overrides = s.settings?.printerOverrides || {};
  const configured = window.__SIM__?.printersConfig?.devices || [
    { id: 'hp_laser_room12', name: 'HP LaserJet Pro M404 (Room 12)', type: 'printer', status: 'Ready' },
    { id: 'epson_color_staff', name: 'Epson EcoTank L3250 (Admin)', type: 'printer', status: 'Ready' },
    { id: 'brother_mono_lib', name: 'Brother HL-L2370DW (Library)', type: 'printer', status: 'Ready' },
    { id: 'ms_pdf', name: 'Microsoft Print to PDF', type: 'pdf', status: 'Ready' }
  ];
  return configured.map((p) => ({
    ...p,
    status: overrides[p.id] || p.status || 'Ready'
  }));
}

export function renderWord(win, body) {
  const s = getState();
  const opts = win.opts || {};
  const content = opts.draftText !== undefined
    ? opts.draftText
    : (opts.content || 'Type your document here...\n\nUse Print (Ctrl+P) to choose one of 3 printers or Microsoft Print to PDF.');
  const fileName = opts.fileName || 'Document1.docx';
  const mode = opts.wordMode || 'edit';
  const printers = getPrinters();
  const saveTargets = listSaveTargets();

  if (mode === 'print') {
    const selectedId = opts.selectedPrinter || printers[0].id;
    const activePrinter = printers.find((p) => p.id === selectedId) || printers[0];
    const copies = Number(opts.copies || 1);
    const orientation = opts.orientation || 'portrait';
    const destId = opts.pdfDestId || 'c_docs';

    body.innerHTML = `
      <div style="display:flex;flex:1;overflow:hidden;font-size:12px;">
        <aside style="width:280px;padding:14px;border-right:1px solid var(--border-color);display:flex;flex-direction:column;gap:10px;overflow-y:auto;" class="scroll-thin">
          <button type="button" class="btn" data-act="back" style="align-self:flex-start;">← Back to Document</button>
          <div style="font-size:17px;font-weight:600;">Print</div>
          <button type="button" class="btn btn-primary" data-act="print-now" style="padding:9px;font-weight:600;">🖨️ Print</button>

          <label style="display:flex;flex-direction:column;gap:4px;">
            <span style="font-weight:600;">Copies</span>
            <input type="number" min="1" max="99" value="${copies}" data-opt="copies" style="padding:6px 8px;border-radius:6px;border:1px solid var(--border-color);" />
          </label>

          <label style="display:flex;flex-direction:column;gap:4px;">
            <span style="font-weight:600;">Printer</span>
            <select data-opt="selectedPrinter" style="padding:7px 8px;border-radius:6px;border:1px solid var(--border-color);">
              ${printers.map((p) => `
                <option value="${p.id}" ${p.id === activePrinter.id ? 'selected' : ''}>
                  ${escapeHtml(p.name)} (${escapeHtml(p.status)})
                </option>
              `).join('')}
            </select>
          </label>

          <div style="padding:8px;border-radius:6px;background:rgba(128,128,128,0.09);font-size:11px;color:${activePrinter.status.toLowerCase().includes('jam') || activePrinter.status.toLowerCase().includes('error') ? 'var(--danger)' : 'var(--text-secondary)'};">
            Status: <strong>${escapeHtml(activePrinter.status)}</strong>
            ${activePrinter.type === 'pdf' ? '<div>Exports a simulated .pdf to your selected destination.</div>' : ''}
          </div>

          ${activePrinter.type === 'pdf' ? `
            <label style="display:flex;flex-direction:column;gap:4px;">
              <span style="font-weight:600;">PDF Save Destination</span>
              <select data-opt="pdfDestId" style="padding:7px 8px;border-radius:6px;border:1px solid var(--border-color);">
                ${saveTargets.map((t) => `
                  <option value="${t.id}" ${t.id === destId ? 'selected' : ''} ${t.disabled ? 'disabled' : ''}>
                    ${escapeHtml(t.label)}${t.disabled ? ' (Unavailable)' : ''}
                  </option>
                `).join('')}
              </select>
            </label>
          ` : ''}

          <label style="display:flex;flex-direction:column;gap:4px;">
            <span style="font-weight:600;">Orientation</span>
            <select data-opt="orientation" style="padding:7px 8px;border-radius:6px;border:1px solid var(--border-color);">
              <option value="portrait" ${orientation === 'portrait' ? 'selected' : ''}>Portrait</option>
              <option value="landscape" ${orientation === 'landscape' ? 'selected' : ''}>Landscape</option>
            </select>
          </label>
        </aside>

        <div style="flex:1;background:rgba(128,128,128,0.16);padding:20px;display:flex;align-items:center;justify-content:center;overflow:auto;">
          <div style="
            background:#fff;color:#111;padding:24px;border-radius:4px;box-shadow:0 12px 30px rgba(0,0,0,0.22);
            white-space:pre-wrap;font-family:Georgia,serif;font-size:11px;line-height:1.5;overflow:hidden;
            width:${orientation === 'landscape' ? '420px' : '290px'};
            height:${orientation === 'landscape' ? '290px' : '390px'};
          ">${escapeHtml(content)}</div>
        </div>
      </div>
    `;

    body.querySelector('[data-act="back"]').onclick = () => {
      opts.wordMode = 'edit';
      renderWord(win, body);
    };

    body.querySelectorAll('[data-opt]').forEach((el) => {
      el.onchange = () => {
        const key = el.dataset.opt;
        opts[key] = key === 'copies' ? Math.max(1, Number(el.value || 1)) : el.value;
        renderWord(win, body);
      };
    });

    body.querySelector('[data-act="print-now"]').onclick = () => {
      if (activePrinter.type !== 'pdf' && (activePrinter.status.toLowerCase().includes('jam') || activePrinter.status.toLowerCase().includes('error'))) {
        s.printJobs.unshift({
          id: Date.now(),
          doc: fileName,
          printer: activePrinter.name,
          copies,
          status: activePrinter.status,
          time: new Date().toLocaleTimeString()
        });
        saveState();
        toast(`Print failed: ${activePrinter.name} is ${activePrinter.status}. Pick another printer or PDF.`);
        return;
      }

      if (activePrinter.type === 'pdf') {
        const target = saveTargets.find((t) => t.id === destId) || saveTargets[0];
        const defaultPdf = `${fileName.replace(/\.[^.]+$/, '')}.pdf`;
        const pdfNameInput = prompt('Save PDF as:', defaultPdf);
        if (!pdfNameInput) return;
        const pdfName = pdfNameInput.toLowerCase().endsWith('.pdf') ? pdfNameInput : `${pdfNameInput}.pdf`;
        const pdfObj = { type: 'file', app: 'pdf', size: '44 KB', content: `[PDF EXPORT]\n\n${content}` };

        if (target.id === 'onedrive') {
          if (!quickSaveToOneDrive(pdfName, pdfObj)) return;
        } else {
          const res = writeFile(target.path, pdfName, pdfObj);
          if (!res.ok) return toast(res.error);
          toast(`Saved "${pdfName}" to ${target.label}`);
        }
        s.printedPdfCount = (s.printedPdfCount || 0) + 1;
        s.printJobs.unshift({
          id: Date.now(),
          doc: pdfName,
          printer: activePrinter.name,
          copies: 1,
          status: `Saved (${target.label})`,
          time: new Date().toLocaleTimeString()
        });
      } else {
        s.printedPhysicalCount = (s.printedPhysicalCount || 0) + 1;
        s.printJobs.unshift({
          id: Date.now(),
          doc: fileName,
          printer: activePrinter.name,
          copies,
          status: 'Printed',
          time: new Date().toLocaleTimeString()
        });
        toast(`Sent ${copies} cop${copies > 1 ? 'ies' : 'y'} of "${fileName}" to ${activePrinter.name}`);
      }

      saveState();
      registerRefreshHook.refreshAll();
      opts.wordMode = 'edit';
      renderWord(win, body);
    };
    return;
  }

  body.innerHTML = `
    <div style="display:flex;align-items:center;gap:6px;padding:6px 10px;background:#2b579a;color:#fff;font-size:12px;flex-wrap:wrap;">
      <strong>Word</strong>
      <button type="button" class="btn" data-act="save">💾 Save</button>
      <button type="button" class="btn" data-act="saveas">Save As...</button>
      <button type="button" class="btn" data-act="onedrive">☁️ Save to OneDrive</button>
      <button type="button" class="btn" data-act="print">🖨️ Print (Ctrl+P)</button>
      <span style="margin-left:auto;opacity:0.85;">${escapeHtml(fileName)}${opts.readOnly ? ' (Read-only)' : ''}</span>
    </div>

    <div style="flex:1;background:rgba(128,128,128,0.12);padding:16px;display:flex;justify-content:center;overflow-y:auto;" class="scroll-thin">
      <textarea ${opts.readOnly ? 'readonly' : ''} style="
        width:100%;max-width:600px;min-height:360px;background:#fff;color:#111;
        padding:22px;border:0;border-radius:4px;box-shadow:0 8px 24px rgba(0,0,0,0.14);
        font-family:Georgia,serif;font-size:13px;line-height:1.6;resize:none;outline:none;
      ">${escapeHtml(content)}</textarea>
    </div>
  `;

  const area = body.querySelector('textarea');
  area.oninput = () => {
    opts.draftText = area.value;
  };

  area.onkeydown = (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
      e.preventDefault();
      body.querySelector('[data-act="save"]').click();
      return;
    }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'p') {
      e.preventDefault();
      opts.wordMode = 'print';
      renderWord(win, body);
    }
  };

  const buildFileObj = () => ({
    type: 'file',
    app: 'word',
    size: `${Math.max(1, Math.ceil((opts.draftText ?? content).length / 40))} KB`,
    content: opts.draftText ?? content
  });

  body.querySelector('[data-act="save"]').onclick = () => {
    const destPath = opts.filePath || ['C:', 'Users', 'Learner', 'Documents'];
    const name = opts.fileName || prompt('Save document as:', 'Document1.docx');
    if (!name) return;
    const res = writeFile(destPath, name, buildFileObj());
    if (!res.ok) return toast(res.error);
    opts.filePath = destPath;
    opts.fileName = name;
    toast(`Saved "${name}" to ${destPath.join('\\')}`);
    registerRefreshHook.refreshAll();
  };

  body.querySelector('[data-act="saveas"]').onclick = () => {
    const targets = listSaveTargets();
    const choice = prompt(
      `Choose destination number:\n${targets.map((t, i) => `${i + 1}. ${t.label}${t.disabled ? ' [Unavailable]' : ''}`).join('\n')}`,
      '1'
    );
    if (!choice) return;
    const target = targets[Number(choice) - 1];
    if (!target || target.disabled) return toast('Invalid or unavailable destination.');
    const name = prompt('File name:', fileName);
    if (!name) return;
    const fileObj = buildFileObj();
    if (target.id === 'onedrive') {
      quickSaveToOneDrive(name, fileObj);
    } else {
      const res = writeFile(target.path, name, fileObj);
      toast(res.ok ? `Saved "${name}" to ${target.label}` : res.error);
    }
    registerRefreshHook.refreshAll();
  };

  body.querySelector('[data-act="onedrive"]').onclick = () => {
    const name = prompt('Save to OneDrive as:', fileName);
    if (!name) return;
    if (quickSaveToOneDrive(name, buildFileObj())) {
      opts.fileName = name;
      renderWord(win, body);
    }
  };

  body.querySelector('[data-act="print"]').onclick = () => {
    opts.wordMode = 'print';
    renderWord(win, body);
  };
}

export function openWordPrintDialog(winId) {
  const win = window.__SIM__?.getWindows?.()?.find((w) => w.id === winId);
  if (!win) return;
  win.opts.wordMode = 'print';
  openApp('word', win.opts);
}