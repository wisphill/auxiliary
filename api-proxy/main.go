package main

import (
	"flag"
	"fmt"
	"io"
	"log"
	"net/http"
	"net/http/httputil"
	"net/url"
	"os"
	"strings"
)

func handler(target *url.URL, file string) http.Handler {
	var proxy *httputil.ReverseProxy
	if target != nil {
		proxy = &httputil.ReverseProxy{
			Rewrite:  func(p *httputil.ProxyRequest) { p.SetURL(target) },
			ErrorLog: log.New(io.Discard, "", 0),
			ErrorHandler: func(w http.ResponseWriter, _ *http.Request, _ error) {
				http.Error(w, "Upstream unavailable", http.StatusBadGateway)
			},
		}
	}
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		status := r.Header.Get("X-Mock-Status")
		r.Header.Del("X-Mock-Status")
		if status == "" {
			data, err := os.ReadFile(file)
			switch {
			case err == nil:
				status = strings.TrimSpace(string(data))
			case !os.IsNotExist(err):
				http.Error(w, "Cannot read status file", 500)
				return
			case proxy != nil:
				proxy.ServeHTTP(w, r)
				return
			default:
				status = "200"
			}
		}
		if code := codes[status]; code != 0 {
			respond(w, code)
		} else {
			http.Error(w, "Expected 200, 401, 502 or 503", 400)
		}
	})
}

var codes = map[string]int{"200": 200, "401": 401, "502": 502, "503": 503}

func respond(w http.ResponseWriter, code int) {
	w.Header().Set("Cache-Control", "no-store")
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	fmt.Fprintf(w, "{\"status\":%d,\"message\":%q}\n", code, http.StatusText(code))
}

func main() {
	if len(os.Args) > 1 && os.Args[1] == "wrap" {
		os.Exit(wrap(os.Args[2:]))
	}
	port := flag.Int("port", 18080, "Loopback port")
	upstream := flag.String("upstream", "", "HTTP(S) test API base URL")
	flag.Parse()
	if flag.NArg() != 0 || *port < 1 || *port > 65535 {
		flag.Usage()
		os.Exit(2)
	}
	var target *url.URL
	if *upstream != "" {
		u, err := url.Parse(*upstream)
		if err != nil || (u.Scheme != "http" && u.Scheme != "https") || u.Hostname() == "" || u.User != nil || u.RawQuery != "" || u.Fragment != "" {
			log.Fatal("Expected HTTP(S) base URL without credentials, query or fragment")
		}
		target = u
	}
	addr := fmt.Sprintf("127.0.0.1:%d", *port)
	log.Printf("http://%s (forwarding enabled: %t)", addr, target != nil)
	log.Fatal(http.ListenAndServe(addr, handler(target, "status")))
}
