// Installed as a test-only file in internal/server by check_webgl_local.py.
package server_test

import (
	"encoding/json"
	"fmt"
	"net"
	"os"
	"path/filepath"
	"testing"
	"time"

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
	endpoints := map[string]string{
		"http":   sv.HTTPAddr(),
		"ws":     fmt.Sprint(sv.WSPort()),
		"public": fmt.Sprint(sv.AdvertisedWSPort()),
	}
	if os.Getenv("BUYU_TEST_ROUTE") == "duel" {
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
		endpoints["duel"] = result.DuelCode
	}

	// The parent runs every browser against this one isolated server.
	dir := os.Getenv("BUYU_TEST_FIXTURE")
	if dir == "" {
		t.Fatal("missing fixture directory")
	}
	data, err := json.Marshal(endpoints)
	if err != nil {
		t.Fatal(err)
	}
	pending := filepath.Join(dir, "starting.json")
	if err := os.WriteFile(pending, data, 0600); err != nil {
		t.Fatal(err)
	}
	if err := os.Rename(pending, filepath.Join(dir, "ready.json")); err != nil {
		t.Fatal(err)
	}
	for {
		if _, err := os.Stat(filepath.Join(dir, "done")); err == nil {
			return
		} else if !os.IsNotExist(err) {
			t.Fatal(err)
		}
		time.Sleep(100 * time.Millisecond)
	}
}
