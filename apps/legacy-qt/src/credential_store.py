from __future__ import annotations

import sys
from typing import Optional

# Base interface para cofre de credenciais
class BaseCredentialStore:
    def is_available(self) -> bool:
        return False

    def save_secret(self, credential_id: str, secret: str) -> bool:
        return False

    def load_secret(self, credential_id: str) -> Optional[str]:
        return None

    def delete_secret(self, credential_id: str) -> bool:
        return False


class InMemoryCredentialStore(BaseCredentialStore):
    """Implementação em memória para testes ou fallback seguro."""

    def __init__(self, available: bool = True) -> None:
        self._available = available
        self._secrets: dict[str, str] = {}

    def is_available(self) -> bool:
        return self._available

    def set_available(self, available: bool) -> None:
        self._available = available

    def save_secret(self, credential_id: str, secret: str) -> bool:
        if not self._available or not credential_id or secret is None:
            return False
        self._secrets[credential_id] = secret
        return True

    def load_secret(self, credential_id: str) -> Optional[str]:
        if not self._available:
            return None
        return self._secrets.get(credential_id)

    def delete_secret(self, credential_id: str) -> bool:
        if not self._available:
            return False
        self._secrets.pop(credential_id, None)
        return True


class WindowsCredentialManagerStore(BaseCredentialStore):
    """
    Implementação nativa do Windows Credential Manager usando ctypes (advapi32.dll).
    Usa CredWriteW, CredReadW, CredDeleteW e CredFree com tipo CRED_TYPE_GENERIC.
    """

    CRED_TYPE_GENERIC = 1
    CRED_PERSIST_LOCAL_MACHINE = 2

    def __init__(self) -> None:
        self._initialized = False
        self._advapi32 = None
        self._cred_read = None
        self._cred_write = None
        self._cred_delete = None
        self._cred_free = None
        self._init_native_apis()

    def _init_native_apis(self) -> None:
        if sys.platform != "win32":
            return
        try:
            import ctypes
            from ctypes import wintypes

            class _CREDENTIALW(ctypes.Structure):
                _fields_ = [
                    ("Flags", wintypes.DWORD),
                    ("Type", wintypes.DWORD),
                    ("TargetName", wintypes.LPWSTR),
                    ("Comment", wintypes.LPWSTR),
                    ("LastWritten", wintypes.FILETIME),
                    ("CredentialBlobSize", wintypes.DWORD),
                    ("CredentialBlob", ctypes.POINTER(ctypes.c_byte)),
                    ("Persist", wintypes.DWORD),
                    ("AttributeCount", wintypes.DWORD),
                    ("Attributes", ctypes.c_void_p),
                    ("TargetAlias", wintypes.LPWSTR),
                    ("UserName", wintypes.LPWSTR),
                ]

            advapi32 = ctypes.WinDLL("advapi32.dll", use_last_error=True)

            cred_read = advapi32.CredReadW
            cred_read.argtypes = [
                wintypes.LPCWSTR,
                wintypes.DWORD,
                wintypes.DWORD,
                ctypes.POINTER(ctypes.POINTER(_CREDENTIALW)),
            ]
            cred_read.restype = wintypes.BOOL

            cred_write = advapi32.CredWriteW
            cred_write.argtypes = [ctypes.POINTER(_CREDENTIALW), wintypes.DWORD]
            cred_write.restype = wintypes.BOOL

            cred_delete = advapi32.CredDeleteW
            cred_delete.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
            cred_delete.restype = wintypes.BOOL

            cred_free = advapi32.CredFree
            cred_free.argtypes = [ctypes.c_void_p]
            cred_free.restype = None

            self._advapi32 = advapi32
            self._cred_structure = _CREDENTIALW
            self._cred_read = cred_read
            self._cred_write = cred_write
            self._cred_delete = cred_delete
            self._cred_free = cred_free
            self._initialized = True
        except Exception:
            self._initialized = False

    def is_available(self) -> bool:
        return self._initialized

    def save_secret(self, credential_id: str, secret: str) -> bool:
        if not self._initialized or not credential_id or secret is None:
            return False
        try:
            import ctypes
            from ctypes import wintypes

            raw_bytes = secret.encode("utf-16le")
            byte_len = len(raw_bytes)
            byte_buffer = (ctypes.c_byte * byte_len).from_buffer_copy(raw_bytes)

            cred = self._cred_structure()
            cred.Flags = 0
            cred.Type = self.CRED_TYPE_GENERIC
            cred.TargetName = credential_id
            cred.Comment = "TV2All Secure Profile Credential"
            cred.CredentialBlobSize = byte_len
            cred.CredentialBlob = ctypes.cast(byte_buffer, ctypes.POINTER(ctypes.c_byte))
            cred.Persist = self.CRED_PERSIST_LOCAL_MACHINE
            cred.AttributeCount = 0
            cred.Attributes = None
            cred.TargetAlias = None
            cred.UserName = "TV2All"

            res = self._cred_write(ctypes.byref(cred), 0)
            return bool(res)
        except Exception:
            return False

    def load_secret(self, credential_id: str) -> Optional[str]:
        if not self._initialized or not credential_id:
            return None
        try:
            import ctypes

            p_cred = ctypes.POINTER(self._cred_structure)()
            res = self._cred_read(credential_id, self.CRED_TYPE_GENERIC, 0, ctypes.byref(p_cred))
            if not res or not p_cred:
                return None

            try:
                blob_size = p_cred.contents.CredentialBlobSize
                blob_ptr = p_cred.contents.CredentialBlob
                if not blob_ptr or blob_size <= 0:
                    return ""
                raw_bytes = ctypes.string_at(blob_ptr, blob_size)
                return raw_bytes.decode("utf-16le")
            finally:
                self._cred_free(p_cred)
        except Exception:
            return None

    def delete_secret(self, credential_id: str) -> bool:
        if not self._initialized or not credential_id:
            return False
        try:
            res = self._cred_delete(credential_id, self.CRED_TYPE_GENERIC, 0)
            return bool(res)
        except Exception:
            return False


_global_credential_store: Optional[BaseCredentialStore] = None


def get_credential_store() -> BaseCredentialStore:
    global _global_credential_store
    if _global_credential_store is None:
        if sys.platform == "win32":
            _global_credential_store = WindowsCredentialManagerStore()
        else:
            _global_credential_store = BaseCredentialStore()
    return _global_credential_store


def set_credential_store(store: Optional[BaseCredentialStore]) -> None:
    """Injeção de store para testes automatizados."""
    global _global_credential_store
    _global_credential_store = store


def build_credential_target(profile_id: str) -> str:
    """Namespace estável para o Windows Credential Manager."""
    return f"TV2All/Xtream/{profile_id}"
