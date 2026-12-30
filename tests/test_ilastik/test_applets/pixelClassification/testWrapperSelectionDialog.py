from threading import Event, get_ident

import pytest
from qtpy import QtCore, QtWidgets

from ilastik.applets.pixelClassification.wrapperSelectionDialog import WrapperSelectionDialog


def test_selection_runs_off_gui_thread(qapp):
    gui_thread = get_ident()
    ready = Event()

    def select(before_evaluation):
        assert get_ident() != gui_thread
        before_evaluation()
        assert ready.wait(timeout=5)
        return [2, 4]

    QtCore.QTimer.singleShot(0, ready.set)
    assert WrapperSelectionDialog.run_selection(select, None) == [2, 4]


@pytest.mark.parametrize("action", ["cancel", "close", "escape"])
def test_cancel_at_evaluation_boundary(qapp, action):
    release = Event()
    events = []

    def select(before_evaluation):
        before_evaluation()
        assert release.wait(timeout=5)
        before_evaluation()
        events.append("second evaluation")

    def interrupt():
        dialog = QtWidgets.QApplication.activeModalWidget()
        if not isinstance(dialog, WrapperSelectionDialog) or "set 1" not in dialog.status.text():
            return
        timer.stop()
        events.append("progress")
        if action == "cancel":
            dialog.cancel.click()
        elif action == "close":
            dialog.close()
        else:
            dialog.reject()
        events.append(dialog.isVisible())
        release.set()

    timer = QtCore.QTimer()
    timer.timeout.connect(interrupt)
    timer.start(10)
    try:
        assert WrapperSelectionDialog.run_selection(select, None) is None
    finally:
        timer.stop()
    assert events == ["progress", True]


def test_failure_and_retry(qapp):
    def fail(before_evaluation):
        raise ValueError("invalid matrix")

    with pytest.raises(ValueError, match="invalid matrix"):
        WrapperSelectionDialog.run_selection(fail, None)
    assert WrapperSelectionDialog.run_selection(lambda callback: [3], None) == [3]
