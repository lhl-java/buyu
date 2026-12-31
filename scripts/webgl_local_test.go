// Installed as a test-only file in internal/server by check_webgl_local.py.
package server_test

import (
	"net"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"testing"

	"buyu_fishing/internal/platform"
	"buyu_fishing/internal/server"
)

func TestBuyuWebGLBrowser(t *testing.T) {
	const local = "127.0.0.1:0"
	cfg := server.Config{
		Dev: true, HTTPAddr: local, TCPAddr: local, WSAddr: local, PublicHost: "127.0.0.1",
		SavePath: filepath.Join(t.TempDir(), "profile.json"), Platform: platform.NewMemoryBridge(20000),
	}
	proxy := os.Getenv("BUYU_TEST_TLS_PROXY")
	if proxy != "" {
		listener, err := net.Listen("tcp", local)
		if err != nil {
			t.Fatal(err)
		}
		cfg.PublicWSPort = uint16(listener.Addr().(*net.TCPAddr).Port)
		cfg.PublicWSTLS = true
		listener.Close()
	}
	sv := server.New(cfg)
	if err := sv.Start(); err != nil {
		t.Fatal(err)
	}
	defer sv.Close()
	if proxy != "" {
		cmd := exec.Command(os.Getenv("BUYU_TEST_PYTHON"), "-B", "scripts/check_webgl_proxy.py",
			proxy, sv.HTTPAddr(), strconv.Itoa(int(sv.WSPort())), strconv.Itoa(int(sv.AdvertisedWSPort())))
		cmd.Dir = filepath.Join("..", "..", "..")
		cmd.Stdout, cmd.Stderr = os.Stdout, os.Stderr
		if err := cmd.Run(); err != nil {
			t.Fatal(err)
		}
		return
	}
	route := os.Getenv("BUYU_TEST_ROUTE")
	cmd := exec.Command(os.Getenv("BUYU_TEST_PYTHON"), "-B", "scripts/check_webgl_boot.py",
		"--sea", os.Getenv("BUYU_TEST_SEA"), "--base", os.Getenv("BUYU_TEST_BASE"),
		"--server", "http://"+sv.HTTPAddr(), "--timeout", "100", "--route", route)
	if route == "duel" {
		// Mint a real challenge from an independent seat, without any wallet award.
		const challenger = 501234
		join, _, _, err := sv.Manager().StartBlitzClimaxRoom(t.Context(), challenger, "出题人", 0, 2,
			"", "127.0.0.1", sv.TCPPort(), sv.WSPort())
		if err != nil {
			t.Fatal(err)
		}
		result, err := sv.Manager().SettleBlitzAndIssueDuelCode(join.RoomId, challenger)
		if err != nil {
			t.Fatal(err)
		}
		cmd.Env = append(os.Environ(), "BUYU_TEST_DUEL="+result.DuelCode)
	}
	cmd.Dir = filepath.Join("..", "..", "..")
	cmd.Stdout = os.Stdout
	cmd.Stderr = os.Stderr
	if err := cmd.Run(); err != nil {
		t.Fatal(err)
	}
}
