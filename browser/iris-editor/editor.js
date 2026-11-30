// Runs only after a toolbar click. No network, storage, or extension privileges.
(() => {
  const panelId = "iris-ace-review-controls";
  if (document.getElementById(panelId)) return;
  const editors = [...document.querySelectorAll(".ace_editor")].filter(node =>
    node.getClientRects().length && node.env?.editor && !node.env.editor.getReadOnly());
  const host = document.createElement("aside");
  host.id = panelId;
  host.style.cssText = "position:fixed;bottom:10px;right:10px;width:min(300px,90vw);z-index:2147483647";
  const panel = host.attachShadow({mode: "open"});
  panel.innerHTML = `<style>
    section{font:14px/1.35 system-ui;background:white;color:#192634;border:1px solid #65768a;border-radius:8px;padding:12px;box-shadow:0 2px 12px #0003}
    header{display:flex;align-items:center;justify-content:space-between}
    label,textarea{display:block}label{margin:8px 0}
    textarea{width:100%;box-sizing:border-box;font:13px monospace}
    p{margin:6px 0}button{cursor:pointer}
    </style><section aria-label="Iris editor controls"><header><strong>Iris editor controls</strong>
    <button aria-label="Close Iris editor controls">Close</button></header><p role="status"></p></section>`;
  document.body.append(host);
  panel.querySelector("button").onclick = () => host.remove();
  const status = panel.querySelector("[role=status]");
  if (editors.length !== 1) {
    status.textContent = "Open a single writable Ace editor, then close and reopen these controls.";
    return;
  }
  const node = editors[0];
  const editor = node.env.editor;
  const session = editor.session;
  let baseline = session.getValue();
  const section = panel.querySelector("section");
  const field = (label) => {
    const wrapper = document.createElement("label");
    wrapper.textContent = label;
    const input = document.createElement("textarea");
    input.setAttribute("aria-label", label);
    wrapper.append(input);
    section.append(wrapper);
    return input;
  };
  const find = field("Find exact code");
  const replacement = field("Replacement code");
  const apply = document.createElement("button");
  apply.textContent = "Apply code replacement";
  section.append(apply);
  status.textContent = "Replace one unique snippet in this editor.";
  apply.onclick = () => {
    if (!node.isConnected || !node.getClientRects().length || node.env?.editor !== editor ||
        editor.session !== session || editor.getReadOnly() || session.getValue() !== baseline) {
      status.textContent = "Source changed. Close and reopen these controls to inspect again.";
      return;
    }
    const original = baseline.replace(/\r\n/g, "\n");
    const before = find.value;
    const after = replacement.value;
    const index = original.indexOf(before);
    if (!before || before === after || index < 0 || original.indexOf(before, index + 1) >= 0) {
      status.textContent = "No edit. Supply a unique, exact snippet and a different replacement.";
      return;
    }
    // Ace indexes use UTF-16 row/column positions. Preserve the rest of the document and undo history.
    const position = offset => {
      const lines = original.slice(0, offset).split("\n");
      return {row: lines.length - 1, column: lines[lines.length - 1].length};
    };
    const range = editor.getSelectionRange().clone();
    const start = position(index);
    const end = position(index + before.length);
    range.setStart(start.row, start.column);
    range.setEnd(end.row, end.column);
    session.replace(range, after);
    baseline = session.getValue();
    const expected = original.slice(0, index) + after + original.slice(index + before.length);
    status.textContent = baseline.replace(/\r\n/g, "\n") === expected
      ? "Verified: code replacement applied." : "Edit attempted. Inspect the source before continuing.";
  };
})();
