from __future__ import annotations

import logging
from typing import Any, Callable, Optional

try:
    from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot
except ImportError as exc:
    raise SystemExit(
        "PySide6 não está instalado. Execute: python -m pip install -r requirements-player.txt"
    ) from exc

from url_security import redact_url

logger = logging.getLogger(__name__)


class CancellationToken:
    """Token cooperativo de cancelamento para tarefas de segundo plano."""

    def __init__(self) -> None:
        self._cancelled: bool = False

    def cancel(self) -> None:
        self._cancelled = True

    def is_cancelled(self) -> bool:
        return self._cancelled


class WorkerSignals(QObject):
    """
    Sinais emitidos por tarefas de segundo plano para a thread de interface gráfica.
    Todos os sinais transmitem a geração (generation: int) para proteção contra resultados obsoletos.
    """
    progress = Signal(int, str, int)   # percentual (0-100), mensagem, generation
    succeeded = Signal(object, int)    # resultado (objeto genérico), generation
    failed = Signal(str, int)          # mensagem de erro sanitizada, generation
    cancelled = Signal(int)            # generation
    finished = Signal(int)             # generation


class BackgroundTask(QRunnable):
    """
    QRunnable para execução assíncrona de funções em QThreadPool.
    Garante:
    - Captura e sanitização de exceções
    - Emissão de sinais vinculados a generation/request_id
    - Cancelamento cooperativo
    - Zero acesso a widgets na thread de background
    """

    def __init__(
        self,
        fn: Callable[..., Any],
        *args: Any,
        generation: int = 0,
        cancel_token: Optional[CancellationToken] = None,
        progress_callback_enabled: bool = False,
        **kwargs: Any,
    ) -> None:
        super().__init__()
        self.fn = fn
        self.args = args
        self.kwargs = kwargs
        self.generation = generation
        self.cancel_token = cancel_token or CancellationToken()
        self.progress_callback_enabled = progress_callback_enabled
        self.signals = WorkerSignals()
        self.setAutoDelete(True)

    def _emit_progress(self, percent: int, message: str) -> None:
        if self.cancel_token.is_cancelled():
            return
        sanitized_msg = redact_url(str(message)) or str(message)
        try:
            self.signals.progress.emit(percent, sanitized_msg, self.generation)
        except RuntimeError:
            pass

    @Slot()
    def run(self) -> None:
        if self.cancel_token.is_cancelled():
            try:
                self.signals.cancelled.emit(self.generation)
                self.signals.finished.emit(self.generation)
            except RuntimeError:
                pass
            return

        import inspect

        # Analisa a assinatura da função para passar exatamente os parâmetros aceitos
        call_kwargs = dict(self.kwargs)
        try:
            sig = inspect.signature(self.fn)
            params = sig.parameters
            accepts_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())

            if self.progress_callback_enabled:
                if accepts_varkw or "progress_callback" in params:
                    call_kwargs["progress_callback"] = self._emit_progress
                if accepts_varkw or "splash_callback" in params:
                    call_kwargs["splash_callback"] = self._emit_progress

            if "cancel_token" not in call_kwargs:
                if accepts_varkw or "cancel_token" in params:
                    call_kwargs["cancel_token"] = self.cancel_token
        except Exception:
            # Fallback seguro caso inspect falhe em built-ins
            if self.progress_callback_enabled:
                call_kwargs["progress_callback"] = self._emit_progress
                call_kwargs["splash_callback"] = self._emit_progress
            if "cancel_token" not in call_kwargs:
                call_kwargs["cancel_token"] = self.cancel_token

        try:
            try:
                result = self.fn(*self.args, **call_kwargs)
            except TypeError:
                # Tenta chamada direta padrão
                result = self.fn(*self.args, **self.kwargs)

            if self.cancel_token.is_cancelled():
                try:
                    self.signals.cancelled.emit(self.generation)
                except RuntimeError:
                    pass
            else:
                try:
                    self.signals.succeeded.emit(result, self.generation)
                except RuntimeError:
                    pass

        except Exception as exc:
            if self.cancel_token.is_cancelled():
                try:
                    self.signals.cancelled.emit(self.generation)
                except RuntimeError:
                    pass
            else:
                error_msg = redact_url(str(exc)) or "Erro inesperado durante operação de rede."
                try:
                    self.signals.failed.emit(error_msg, self.generation)
                except RuntimeError:
                    pass
        finally:
            try:
                self.signals.finished.emit(self.generation)
            except RuntimeError:
                pass
