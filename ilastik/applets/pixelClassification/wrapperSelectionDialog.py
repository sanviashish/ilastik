"""Run the wrapper search without blocking the Qt event loop."""

from concurrent.futures import CancelledError

from qtpy import QtCore, QtWidgets


class _SelectionThread(QtCore.QThread):
    progress = QtCore.Signal(int)

    def __init__(self, select, parent):
        super().__init__(parent)
        self.select = select
        self.result = None
        self.error = None
        self.count = 0

    def _before_evaluation(self):
        if self.isInterruptionRequested():
            raise CancelledError()
        self.count += 1
        self.progress.emit(self.count)

    def run(self):
        try:
            self.result = self.select(self._before_evaluation)
        except CancelledError:
            pass
        except Exception as exc:
            self.error = exc


class WrapperSelectionDialog(QtWidgets.QDialog):
    """Keep the parent modal until the worker has stopped using the feature matrix."""

    def __init__(self, select, parent):
        super().__init__(parent)
        self.setWindowTitle("Selecting features")
        layout = QtWidgets.QVBoxLayout(self)
        self.status = QtWidgets.QLabel("Starting wrapper search…")
        layout.addWidget(self.status)
        progress = QtWidgets.QProgressBar()
        progress.setRange(0, 0)  # The search determines how many sets to evaluate.
        layout.addWidget(progress)
        self.cancel = QtWidgets.QPushButton("Cancel")
        self.cancel.clicked.connect(self.reject)
        layout.addWidget(self.cancel)
        self.cancelled = False
        self.worker = _SelectionThread(select, self)
        self.worker.progress.connect(self._progress)
        self.worker.finished.connect(self.accept)

    def _progress(self, count):
        if not self.cancelled:
            self.status.setText(f"Evaluating feature set {count}…")

    def reject(self):
        # Escape and the window close button must also wait for the current evaluation.
        self.cancelled = True
        self.cancel.setEnabled(False)
        self.status.setText("Cancelling after the current evaluation…")
        self.worker.requestInterruption()

    @classmethod
    def run_selection(cls, select, parent):
        dialog = cls(select, parent)
        try:
            dialog.worker.start()
            dialog.exec_()
        finally:
            dialog.worker.requestInterruption()
            dialog.worker.wait()
            dialog.deleteLater()

        if dialog.cancelled:
            return None
        if dialog.worker.error is not None:
            raise dialog.worker.error
        return dialog.worker.result
