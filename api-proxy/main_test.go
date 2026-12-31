package main

import (
	"io"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestOverrides(t *testing.T) {
	file := filepath.Join(t.TempDir(), "status")
	upstream := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		body, _ := io.ReadAll(r.Body)
		if r.Method != "POST" || r.RequestURI != "/base/path?q=1" || string(body) != "test" {
			t.Error("unexpected upstream request")
		}
		w.WriteHeader(201)
	}))
	defer upstream.Close()
	u, _ := url.Parse(upstream.URL + "/base")
	h := handler(u, file)
	check := func(server http.Handler, status string, want int) {
		t.Helper()
		req := httptest.NewRequest("POST", "/path?q=1", strings.NewReader("test"))
		if status != "" {
			req.Header.Set("X-Mock-Status", status)
		}
		w := httptest.NewRecorder()
		server.ServeHTTP(w, req)
		if w.Code != want {
			t.Fatalf("got %d, want %d", w.Code, want)
		}
	}
	check(handler(nil, file), "", 200)
	check(h, "", 201)
	for value, want := range map[string]int{"502\n": 502, "503": 503, "401": 401, "200": 200, "": 400, "bad": 400} {
		if err := os.WriteFile(file, []byte(value), 0600); err != nil {
			t.Fatal(err)
		}
		check(h, "", want)
		check(h, "401", 401)
	}
	if err := os.Remove(file); err != nil {
		t.Fatal(err)
	}
	check(h, "", 201)
	check(h, "bad", 400)
}
