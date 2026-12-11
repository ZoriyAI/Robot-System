"""Select a complete non-Secure-Boot OVMF pair installed by the host distro."""

from dataclasses import dataclass
from pathlib import Path
from shutil import copyfile


SYSTEM_SHARE = Path("/usr/share")


@dataclass(frozen=True)
class QemuFirmware:
    code: Path
    variables: Path
    format: str

    def drives(self, run):
        # Copy the template into this run. QEMU only writes to that copy.
        template = "vars.fd" if self.format == "raw" else "vars.qcow2"
        copyfile(self.variables, run / template)
        code_path = str(self.code).replace(",", ",,")
        return ["-drive", f"if=pflash,format={self.format},readonly=on,file={code_path}",
                "-drive", f"if=pflash,format={self.format},file={template}"]


def installed_firmware():
    layouts = (("OVMF", "fd", "raw"), ("edk2/ovmf", "qcow2", "qcow2"))
    for folder, extension, image_format in layouts:
        directory = SYSTEM_SHARE / folder
        code = directory / f"OVMF_CODE_4M.{extension}"
        variables = directory / f"OVMF_VARS_4M.{extension}"
        if code.is_file() and variables.is_file():
            return QemuFirmware(code, variables, image_format)
    return None


def require_firmware():
    firmware = installed_firmware()
    if firmware is None:
        raise FileNotFoundError("Install a matching 4 MiB OVMF code and variables pair (Ubuntu ovmf or Fedora edk2-ovmf).")
    return firmware
