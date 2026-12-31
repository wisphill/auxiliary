package main

import (
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
)

func main() {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { w.WriteHeader(204) }))
	defer server.Close()
	client := &http.Client{Transport: &http.Transport{Proxy: nil}}
	urls := []string{server.URL}
	if os.Getenv("LOOPBACK_ONLY") == "" {
		urls = append([]string{"https://api.example.invalid/test"}, urls...)
	}
	for _, url := range urls {
		resp, err := client.Get(url)
		if err != nil {
			panic(err)
		}
		resp.Body.Close()
		fmt.Println(resp.StatusCode)
	}
}
