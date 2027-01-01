// Only these functions may be called from rendered controls.
(() => {
  const click = {
    openCase: node => { csd(); desk.openRecord(node.dataset.arg); },
    _containHostConsole: node => _containHostConsole(node.dataset.arg, node.dataset.item),
    _doTriage: node => _doTriage(node.dataset.arg, node.dataset.item),
    _edrExpandAll: node => _edrExpandAll(node.dataset.arg === 'true'),
    _edrToggleDet: node => _edrToggleDet(node),
    _edrToggleHost: node => _edrToggleHost(node),
    _saveNote: node => _saveNote(node.dataset.arg),
    _sdTab: node => _sdTab(node, node.dataset.arg),
    _showVerdict: node => _showVerdict(node.dataset.arg, node.dataset.item),
    _siemSortBy: node => _siemSortBy(node.dataset.arg),
    actionForTool,
    backToChooser,
    backdropCloseguide: (node, event) => { if (node === event.target) closeGuide(); },
    backdropClosepaywall: (node, event) => { if (node === event.target) closePaywall(); },
    bh,
    cancelLevel,
    cancelResume,
    ccum,
    ceod,
    cfm,
    choosePath: node => choosePath(node.dataset.arg),
    civm,
    cjd,
    cjm,
    cjum,
    closeAtt,
    closeChecklist,
    closeCiPanel,
    closeFiles,
    closeGuide,
    closeHrPortal,
    closeMeeting,
    closePaywall,
    confirmLevel: node => confirmLevel(node.dataset.arg),
    confirmResume,
    confirmStartOver,
    continueDesk,
    csd,
    cw: node => cw(node.dataset.arg),
    deleteAccount,
    dismissHint,
    ed,
    editCampaign: node => { cjd(); ocum(node.dataset.arg); },
    editTicket: node => { cjd(); ojum(node.dataset.arg); },
    goUpgrade,
    hideVerdict: () => { document.getElementById('sdVerdictPanel').style.display='none'; },
    hintNext,
    hintPrev,
    jdSwitch: node => jdSwitch(node.dataset.arg),
    loadTool: node => loadTool(node.dataset.arg),
    mw: node => mw(node),
    ocd: node => ocd(node.dataset.arg),
    ocum: node => ocum(node.dataset.arg),
    ofm,
    oivm: node => oivm(node.dataset.arg),
    ojd: node => ojd(node.dataset.arg),
    ojum: node => ojum(node.dataset.arg),
    openAtt: node => openAtt(Number(node.dataset.arg)),
    openGuide,
    openMeeting,
    openPage: node => desk.open(node.dataset.arg),
    osd: node => osd(node.dataset.arg),
    postJournal,
    privacy: (node, event) => {
      event.preventDefault();
      alert('FirstDesk Privacy Policy\\n\\n• We store your email, name, and simulation progress so you can resume training.\\n• Passwords are hashed; we never see or store your plaintext password.\\n• Your data is not shared with third parties.\\n• You can delete your account and all data at any time from the dashboard.');
    },
    resolveInvoice,
    setAuthMode: node => setAuthMode(node.dataset.arg),
    sf,
    sgTab: node => sgTab(node.dataset.arg),
    signout,
    startCareer: node => startCareer(node.dataset.arg),
    startFromJD,
    startNextDay,
    submitChecklist,
    submitFiles,
    submitHrPortal,
    submitMeeting,
    submitVerdict: node => _doTriage(node.dataset.arg, document.getElementById('sdVerdictPanel').dataset.action),
    tgAlertAct: node => tgAlertAct(node.dataset.arg, node.dataset.item, node.dataset.option),
    tgEditorPick: node => tgEditorPick(node.dataset.arg, node.dataset.item),
    tgEditorSubmit: node => tgEditorSubmit(node.dataset.arg, node.dataset.item),
    tgSqlRun: node => tgSqlRun(node.dataset.arg),
    tryAsGuest,
    updateCampaign,
    updateTicket,
    useDemo,
    xw: node => xw(node),
  };

  const submit = {
    submitAuth: (node, event) => { event.preventDefault(); submitAuth(event); },
    tgDashAns: (node, event) => { event.preventDefault(); tgDashAns(node.dataset.arg, node.dataset.item, node); },
  };

  const mousedown = {
    sd: (node, event) => sd(event, node.dataset.arg),
  };

  const change = {
    tgCrmAdv: node => tgCrmAdv(node.dataset.arg, node.dataset.item, node.value),
    tgTableUpd: node => tgTableUpd(node.dataset.arg, node),
  };

  const dragover = {
    dragStyle: (node, event) => { event.preventDefault();node.classList.add('gt-kcol-drop-target'); },
  };

  const dragleave = {
    dragStyle: (node, event) => { node.classList.remove('gt-kcol-drop-target'); },
  };

  const drop = {
    tgKanbanDrop: (node, event) => tgKanbanDrop(event, node.dataset.arg, node.dataset.item),
  };

  const dragstart = {
    tgKanbanDrag: (node, event) => tgKanbanDrag(event, node.dataset.arg, node),
  };

  const dragend = {
    dragStyle: (node, event) => { node.classList.remove('dragging'); },
  };

  const keydown = {
    tgTermRun: (node, event) => { if (event.key === 'Enter') tgTermRun(node.dataset.arg); },
  };

  const handlers = {click, submit, mousedown, change, dragover, dragleave, drop, dragstart, dragend, keydown};
  for (const [type, actions] of Object.entries(handlers)) {
    document.addEventListener(type, event => {
      const control = event.target.closest('[data-' + type + ']');
      if (!control || control.disabled) return;
      const key = control.getAttribute('data-' + type);
      if (Object.hasOwn(actions, key)) actions[key](control, event);
    });
  }
  document.addEventListener('keydown', event => {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    if (!event.target.matches('[role=button][data-click]')) return;
    event.preventDefault();
    event.target.click();
  });
})();
