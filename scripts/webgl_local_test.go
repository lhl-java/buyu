// Installed as a test-only file in internal/server by check_webgl_local.py.
package server_test

import (
	"os"
	"os/exec"
	"path/filepath"
	"testing"

	"buyu_fishing/internal/platform"
	"buyu_fishing/internal/server"
)

func TestBuyuWebGLBrowser(t *testing.T) {
	const local = "127.0.0.1:0"
	sv := server.New(server.Config{
		Dev: true, HTTPAddr: local, TCPAddr: local, WSAddr: local, PublicHost: "127.0.0.1",
		SavePath: filepath.Join(t.TempDir(), "profile.json"), Platform: platform.NewMemoryBridge(20000),
	})
	if err := sv.Start(); err != nil {
		t.Fatal(err)
	}
	defer sv.Close()
	cmd := exec.Command(os.Getenv("BUYU_TEST_PYTHON"), "-B", "scripts/check_webgl_boot.py",
		"--sea", os.Getenv("BUYU_TEST_SEA"), "--base", os.Getenv("BUYU_TEST_BASE"),
		"--server", "http://"+sv.HTTPAddr(), "--timeout", "100")
	cmd.Dir = filepath.Join("..", "..", "..")
	cmd.Stdout = os.Stdout
	cmd.Stderr = os.Stderr
	if err := cmd.Run(); err != nil {
		t.Fatal(err)
	}
}
