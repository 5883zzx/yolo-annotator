"""应用入口。"""

from __future__ import annotations

import sys
import traceback

from .config import APP_NAME


def _install_excepthook(app) -> None:
    # 只有 GUI 路径才需要 QMessageBox；--self-check 不导入 Qt，Qt DLL 被拦截时也能留下诊断。
    from PySide6.QtWidgets import QMessageBox

    def hook(exc_type, exc_value, exc_tb):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return
        detail = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        QMessageBox.critical(None, "程序出错了", f"{exc_type.__name__}: {exc_value}\n\n{detail[-1500:]}")
        sys.__excepthook__(exc_type, exc_value, exc_tb)

    sys.excepthook = hook


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv if argv is None else argv)
    # 离屏冒烟入口：verify.ps1 用真实 exe 跑，不改变正常启动路径。
    if "--smoke" in args:
        from .smoke import main as smoke_main

        return smoke_main(args[args.index("--smoke"):])
    # 干净机验收探针（#35）：accept.ps1 用真实 exe 跑 C2/C3，同样不改变正常启动路径。
    if "--acceptance-probe" in args:
        from .acceptance import main as acceptance_main

        return acceptance_main(args[args.index("--acceptance-probe"):])
    # 安装器装完后用它证明「这台机器真能跑」；失败时结果写进诊断目录。
    if "--self-check" in args:
        from .selfcheck import main as selfcheck_main

        return selfcheck_main(args[args.index("--self-check"):])
    # 失败页/程序内「导出诊断信息」用它打包日志与系统信息。
    if "--export-diagnostics" in args:
        from .diagnostics import export_main

        return export_main(args[args.index("--export-diagnostics"):])

    # 放到最后才导入 Qt：安装器自检与诊断导出不依赖 GUI，Qt DLL 坏了也能报出真实原因。
    from PySide6.QtWidgets import QApplication

    app = QApplication(args)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    _install_excepthook(app)

    from .ui.main_window import MainWindow

    window = MainWindow()
    window.show()
    window.start_startup_check()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
