package main

import (
	"crypto/sha256"
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"testing"
)

func TestDownload(t *testing.T) {
	for _, mode := range []string{"resume", "restart", "corrupt", "private", "offline", "badRange"} {
		t.Run(mode, func(t *testing.T) {
			p := filepath.Join(t.TempDir(), "Türkçe test.gguf")
			data := []byte("GGUFdeneme")
			m := Model{"test", int64(len(data)), fmt.Sprintf("%x", sha256.Sum256(data))}
			os.WriteFile(p+".part", data[:4], 0600)
			s := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				switch mode {
				case "offline":
					t.Error("unexpected request")
				case "private":
					w.WriteHeader(401)
				case "corrupt":
					w.Write([]byte("GGUFyanlis"))
				case "restart":
					w.Write(data)
				default:
					if r.Header.Get("Range") != "bytes=4-" {
						t.Error("missing range")
					}
					start := 4
					if mode == "badRange" {
						start = 3
					}
					w.Header().Set("Content-Range", fmt.Sprintf("bytes %d-9/10", start))
					w.WriteHeader(206)
					w.Write(data[4:])
				}
			}))
			defer s.Close()
			if mode == "offline" {
				os.WriteFile(p, data, 0600)
			}
			err := ensure(p, s.URL, m)
			bad := mode == "corrupt" || mode == "private" || mode == "badRange"
			if (err != nil) != bad {
				t.Fatal(err)
			}
			b, e := os.ReadFile(p)
			if bad && e == nil || !bad && string(b) != string(data) {
				t.Fatal("unsafe file")
			}
		})
	}
}
