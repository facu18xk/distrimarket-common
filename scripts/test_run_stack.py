import os
from pathlib import Path
import tempfile
import subprocess
import sys
import unittest
from unittest.mock import MagicMock, patch

import run_stack as stack


class StackTests(unittest.TestCase):
    def test_disabled_cache_does_not_require_redis(self):
        with patch.object(stack.socket, 'create_connection') as connect:
            stack.check_redis({'CACHE_ENABLED': 'false'})
        connect.assert_not_called()

    def test_redis_auth_database_and_ping_use_shared_configuration(self):
        connection = MagicMock()
        connection.makefile.return_value.__enter__.return_value.readline.side_effect = [
            b'+OK\r\n', b'+OK\r\n', b'+PONG\r\n']
        with patch.object(stack.socket, 'create_connection') as connect:
            connect.return_value.__enter__.return_value = connection
            stack.check_redis({'REDIS_HOST': 'cache.local', 'REDIS_PORT': '6380',
                               'REDIS_PASSWORD': 'secret', 'REDIS_DATABASE': '2'})
        connect.assert_called_once_with(('cache.local', 6380), timeout=3)
        self.assertEqual(connection.sendall.call_count, 3)
        self.assertIn(b'AUTH', connection.sendall.call_args_list[0].args[0])
        self.assertIn(b'SELECT', connection.sendall.call_args_list[1].args[0])
        self.assertIn(b'PING', connection.sendall.call_args_list[2].args[0])

    def test_wrong_password_fails_before_services_start_without_leaking_secret(self):
        connection = MagicMock()
        connection.makefile.return_value.__enter__.return_value.readline.return_value = b'-WRONGPASS secret\r\n'
        with patch.object(stack.socket, 'create_connection') as connect:
            connect.return_value.__enter__.return_value = connection
            with self.assertRaisesRegex(RuntimeError, 'autenticación') as error:
                stack.check_redis({'REDIS_PASSWORD': 'secret'})
        self.assertNotIn('secret', str(error.exception))

    def test_occupied_port_is_not_enough_to_verify_redis(self):
        connection = MagicMock()
        connection.makefile.return_value.__enter__.return_value.readline.side_effect = [b'+OK\r\n', b'HTTP/1.1 200 OK\r\n']
        with patch.object(stack.socket, 'create_connection') as connect:
            connect.return_value.__enter__.return_value = connection
            with self.assertRaisesRegex(RuntimeError, 'PING'):
                stack.check_redis({})

    def test_changed_configuration_cannot_silently_reuse_service(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            common = workspace / 'distrimarket-common'
            common.mkdir()
            env = common / '.env.local'
            env.write_text('CACHE_ENABLED=true\n')
            repo = workspace / 'service'
            (repo / 'target').mkdir(parents=True)
            pid = repo / 'target/demo.pid'
            pid.write_text('123\n')
            os.utime(pid, (100, 100))
            os.utime(env, (200, 200))
            with patch.object(stack, 'WORKSPACE', workspace):
                with self.assertRaisesRegex(RuntimeError, '--restart'):
                    stack.check_configuration(repo)

    def test_restart_refuses_pid_reused_by_unrelated_process(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / 'target').mkdir()
            (repo / 'target/demo.pid').write_text(str(os.getpid()))
            with patch.object(stack.os, 'killpg') as kill:
                with self.assertRaisesRegex(RuntimeError, 'verificar'):
                    stack.stop_service(repo)
            kill.assert_not_called()

    def test_restart_stops_managed_process_and_removes_pid(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / 'service'
            (repo / 'target').mkdir(parents=True)
            process = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)', 'ExampleApplication'],
                                       cwd=repo, start_new_session=True)
            pid_file = repo / 'target/demo.pid'
            pid_file.write_text(str(process.pid))
            try:
                with patch.object(stack, 'WORKSPACE', Path(tmp)), \
                     patch.object(stack, 'SERVICES', [('service', 'ExampleApplication', 12345, '/')]), \
                     patch.object(stack, 'port_open', return_value=False):
                    stack.stop_service(repo)
                self.assertEqual(process.wait(timeout=3), -15)
                self.assertFalse(pid_file.exists())
            finally:
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=3)


if __name__ == '__main__':
    unittest.main()
