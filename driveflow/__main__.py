import sys
import os
import json
import tempfile
from pathlib import Path

from PySide6.QtCore import QLockFile, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from . import theme
from .marca import PRODUTO, canal_de_atualizacao, icone_do_programa

from .auth import Auth
from .storage import Database, data_dir
from .ui import MainWindow
from .upload import Manager
from . import startup, dialogs
from .version import __version__
from .firebase_monitor import attach_monitor


def _assinatura_ok():
    """A licença e a atualização da Nexotool conferem assinaturas Ed25519: o pacote precisa carregar o cryptography.
    Uma assinatura falsa tem de ser recusada como inválida, não por falta da biblioteca."""
    import base64
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.serialization import load_der_public_key
    from marca_ui import licenca

    chave = load_der_public_key(base64.b64decode(licenca.CHAVE_PUBLICA_SITE))
    try:
        chave.verify(bytes(64), b'teste')
    except InvalidSignature:
        return True
    return False


def main():
    smoke_dir = None
    smoke_output = None
    capture = None
    args = sys.argv[1:]
    if len(sys.argv) == 3 and sys.argv[1] == '--smoke-test':
        smoke_output = Path(sys.argv[2]).resolve()
        smoke_dir = tempfile.TemporaryDirectory(prefix='driveflow-smoke-')
        os.environ['DRIVEFLOW_DATA_DIR'] = smoke_dir.name
        os.environ['QT_QPA_PLATFORM'] = 'offscreen'
    elif '--captura' in args[:-1]:
        # Só no CI: tela da janela com dados vazios, em claro ou escuro, salva em PNG.
        capture = Path(args[args.index('--captura') + 1]).resolve()
        smoke_dir = tempfile.TemporaryDirectory(prefix='driveflow-captura-')
        os.environ['DRIVEFLOW_DATA_DIR'] = smoke_dir.name
    if os.name == 'nt':
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('DriveFlow.Desktop.1')
    app = QApplication(sys.argv)
    app.setApplicationName('DriveFlow')
    app.setApplicationVersion(__version__)
    app.setOrganizationName('DriveFlow')
    dark = True if 'escuro' in args else (False if 'claro' in args else None)
    brand = theme.aplicar(app, dark)
    icon = icone_do_programa(brand.id)
    if icon:
        app.setWindowIcon(QIcon(str(icon)))
    lock = QLockFile(str(data_dir() / 'application.lock'))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        dialogs.message(None, 'O DriveFlow já está aberto neste usuário do Windows.')
        return 1
    db, auth = Database(), Auth()
    monitor = attach_monitor(db)
    if not smoke_output and not capture:
        try:
            startup.set_enabled(db.setting('start_with_windows', True))
        except OSError:
            db.event('', 'WINDOWS_STARTUP_REGISTRATION_FAILED')
    db.event('', 'APPLICATION_STARTED')
    window = MainWindow(db, auth, Manager(db, auth), None if smoke_output or capture else canal_de_atualizacao(brand.id))
    if not (smoke_output or capture):
        window.exigir_licenca(PRODUTO)  # só na Nexotool (licença do site, por cupom); a Datarestore abre livre
    window.show()
    if capture:
        def save_capture():
            window.grab().save(str(capture))
            window.close()
        QTimer.singleShot(1500, save_capture)
    if smoke_output:
        def finish_smoke():
            # Check optional packaged dependencies without accessing credentials or the network.
            from google.cloud import firestore
            from google.auth.credentials import AnonymousCredentials
            import qrcode
            client = firestore.Client(project='driveflow-smoke', credentials=AnonymousCredentials())
            reference = client.collection('computers').document('smoke')
            transport = client._firestore_api
            qr = qrcode.QRCode()
            qr.add_data('driveflow-smoke')
            qr.make(fit=True)
            monitoring_dependencies = bool(reference.path and transport and qr.get_matrix())
            signature = _assinatura_ok()
            client.close()
            smoke_output.write_text(json.dumps({'ok': True, 'monitoring_dependencies': monitoring_dependencies, 'signature': signature, 'version': __version__, 'title': window.windowTitle(), 'pages': window.pages.count(), 'icon': not window.windowIcon().isNull(), 'assets': all(not icon.isNull() for icon in window.action_icons.values())}), encoding='utf-8')
            window.close()
        QTimer.singleShot(500, finish_smoke)
    code = app.exec()
    db.on_change = None
    if monitor:
        monitor.close()
    lock.unlock()
    db.conn.close()
    if smoke_dir:
        smoke_dir.cleanup()
    if window.update_job:
        from .updater import launch_install
        try:
            launch_install(window.update_job)
        except OSError:
            dialogs.message(None, 'Não foi possível iniciar o atualizador. O executável anterior foi preservado. Abra o DriveFlow novamente.', 'Atualização')
    return code


if __name__ == '__main__':
    sys.exit(main())
