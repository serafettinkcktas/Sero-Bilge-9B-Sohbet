package main

import (
	"bufio"
	"context"
	"crypto/sha256"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"time"
)

const base = "https://huggingface.co/Serafettin/Sero-Bilge-9B-Sohbet/resolve/72430e83524a65918da471870361dfb48e5f72bf/gguf/"

var backend = "CPU"

type Model struct {
	Q    string
	Size int64
	Hash string
}

var models = []Model{{"Q4_K_M", 5531037792, "f8d369c603d483bc74cdc66c776c0d8663439e956d83a149a6d609e0303d9633"}, {"Q5_K_M", 6444675168, "9a3a93a15acaf2b5dc0a2731176ae1b7057538e0e691ac86bed0890226559c74"}, {"Q8_0", 9602703456, "a5f73c264b255fa696c8a9c68efa4081f93be0df81fc46b4893db1369804bfca"}}

func check(p string, m Model) error {
	f, e := os.Open(p)
	if e != nil {
		return e
	}
	defer f.Close()
	h := sha256.New()
	n, e := io.Copy(h, f)
	if e != nil {
		return e
	}
	if n != m.Size || fmt.Sprintf("%x", h.Sum(nil)) != m.Hash {
		return fmt.Errorf("Boyut veya SHA-256 hatası: %s. Dosyayı başka bir yere taşıyıp yeniden deneyin", p)
	}
	return nil
}
func ensure(p, url string, m Model) error {
	if _, e := os.Stat(p); !os.IsNotExist(e) {
		return check(p, m)
	}
	tmp := p + ".part"
	var n int64
	if st, e := os.Stat(tmp); e == nil {
		n = st.Size()
	}
	if n < m.Size {
		ctx, cancel := context.WithCancel(context.Background())
		defer cancel()
		timer := time.AfterFunc(2*time.Minute, cancel)
		defer timer.Stop()
		req, e := http.NewRequestWithContext(ctx, "GET", url, nil)
		if e != nil {
			return e
		}
		if n > 0 {
			req.Header.Set("Range", fmt.Sprintf("bytes=%d-", n))
		}
		r, e := http.DefaultClient.Do(req)
		if e != nil {
			return errors.New("Bağlantı kurulamadı. İnternetinizi kontrol edip tekrar deneyin")
		}
		defer r.Body.Close()
		flags := os.O_WRONLY | os.O_CREATE
		switch r.StatusCode {
		case 206:
			if r.Header.Get("Content-Range") != fmt.Sprintf("bytes %d-%d/%d", n, m.Size-1, m.Size) {
				return errors.New("İndirme aralığı geçersiz")
			}
			flags |= os.O_APPEND
		case 200:
			n = 0
			flags |= os.O_TRUNC
		case 401, 403:
			return fmt.Errorf("Depo özel. Yetkili hesabınızla %s dosyasını indirip şu konuma koyun: %s", url, p)
		default:
			return fmt.Errorf("İndirme hatası: HTTP %d", r.StatusCode)
		}
		f, e := os.OpenFile(tmp, flags, 0600)
		if e != nil {
			return e
		}
		for n < m.Size {
			k, err := io.CopyN(f, r.Body, min(4<<20, m.Size-n))
			n += k
			timer.Reset(2 * time.Minute)
			fmt.Printf("\rİndiriliyor: %.2f / %.2f GB", float64(n)/1e9, float64(m.Size)/1e9)
			if err != nil {
				f.Close()
				return fmt.Errorf("İndirme kesildi (%v). Devam için tekrar başlatın", err)
			}
		}
		if e = f.Close(); e != nil {
			return e
		}
		fmt.Println()
	}
	fmt.Println("SHA-256 doğrulanıyor…")
	if e := check(tmp, m); e != nil {
		return e
	}
	return os.Rename(tmp, p)
}
func run() error {
	exe, e := os.Executable()
	if e != nil {
		return e
	}
	dir := filepath.Dir(exe)
	server := filepath.Join(dir, "llama-server")
	if runtime.GOOS == "windows" {
		server += ".exe"
	}
	if _, e = os.Stat(server); e != nil {
		return e
	}
	fmt.Println("Sero-Bilge-9B-Sohbet  •  " + backend + "  •  Deneysel\nBilge ile geliştirilmiştir — https://bilge.gov.tr/license\n1  Q4_K_M   5,53 GB\n2  Q5_K_M   6,44 GB  (varsayılan)\n3  Q8_0     9,60 GB\nİlk kullanımda seçilen model Hugging Face üzerinden indirilir.")
	fmt.Print("Seçim [2]: ")
	line, _ := bufio.NewReader(os.Stdin).ReadString('\n')
	i, ok := map[string]int{"1": 0, "2": 1, "": 1, "3": 2}[strings.TrimSpace(line)]
	if !ok {
		return errors.New("Geçersiz seçim: 1, 2 veya 3 girin")
	}
	m := models[i]
	name := "Sero-Bilge-9B-Sohbet-" + m.Q + ".gguf"
	folder := filepath.Join(dir, "gguf")
	if e = os.MkdirAll(folder, 0755); e != nil {
		return e
	}
	p := filepath.Join(folder, name)
	fmt.Println("Model kontrol ediliyor:", p)
	if e = ensure(p, base+name, m); e != nil {
		return e
	}
	l, e := net.Listen("tcp4", "127.0.0.1:8181")
	if e != nil {
		l, e = net.Listen("tcp4", "127.0.0.1:0")
		if e != nil {
			return e
		}
	}
	port := fmt.Sprint(l.Addr().(*net.TCPAddr).Port)
	l.Close()
	url := "http://127.0.0.1:" + port
	layers := "auto"
	if backend == "CPU" || os.Getenv("SERO_CPU") == "1" {
		layers = "0"
	}
	cmd := exec.Command(server, "-m", p, "--alias", "Sero-Bilge-9B-Sohbet", "--host", "127.0.0.1", "--port", port, "-ngl", layers, "-c", "4096", "-np", "1", "--jinja", "--temp", "0", "--repeat-penalty", "1.0")
	cmd.Dir = dir
	cmd.Stdout = os.Stdout
	cmd.Stderr = os.Stderr
	if e = cmd.Start(); e != nil {
		return e
	}
	done := make(chan error, 1)
	go func() { done <- cmd.Wait() }()
	client := http.Client{Timeout: 2 * time.Second}
	for tries := 0; tries < 300; tries++ {
		select {
		case e := <-done:
			return fmt.Errorf("Sunucu erken kapandı (%v). Sürücü ve belleği kontrol edin", e)
		case <-time.After(time.Second):
		}
		r, err := client.Get(url + "/health")
		if err != nil {
			continue
		}
		r.Body.Close()
		if r.StatusCode != 200 {
			continue
		}
		fmt.Println("Hazır:", url, " • Kapatmak için Ctrl+C")
		if os.Getenv("SERO_NO_BROWSER") != "1" {
			open := exec.Command("xdg-open", url)
			if runtime.GOOS == "windows" {
				open = exec.Command("rundll32.exe", "url.dll,FileProtocolHandler", url)
			}
			if open.Start() == nil {
				go open.Wait()
			}
		}
		return <-done
	}
	cmd.Process.Kill()
	<-done
	return errors.New("Başlatma zaman aşımı")
}
func main() {
	if e := run(); e != nil {
		fmt.Fprintln(os.Stderr, "Hata:", e)
		os.Exit(1)
	}
}
