import unittest
from unittest.mock import patch

from model_server.acceleration import nvidia_devices, parse_devices, select_backend


class AccelerationTest(unittest.TestCase):
    def test_auto_requires_a_verified_runtime_and_actual_free_memory(self):
        devices = parse_devices("GPU-1234, NVIDIA A, 16384\nGPU-abcd, NVIDIA B, 2048\ninvalid, Fake, 65535")
        required = 8 * 1024**3
        self.assertEqual(select_backend("auto", "cpu", devices, required)["reason"], "no_cuda_runtime")
        self.assertEqual(select_backend("auto", "cuda", devices, required)["device"], "GPU-1234")
        self.assertEqual(select_backend("auto", "cuda", devices, 20 * 1024**3)["selected"], "cpu")
        with self.assertRaisesRegex(ValueError, "insufficient vram"):
            select_backend("gpu", "cuda", devices, 20 * 1024**3)

    @patch("model_server.acceleration.shutil.which", return_value=None)
    def test_a_cpu_guest_reports_no_detected_devices(self, _which):
        self.assertEqual(nvidia_devices(), [])
        self.assertEqual(select_backend("auto", "cuda", [], 1024),
                         {"selected": "cpu", "reason": "no_nvidia_device"})
