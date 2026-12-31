package main

import (
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/tls"
	"crypto/x509"
	"encoding/pem"
	"fmt"
	"io"
	"log"
	"math/big"
	"net"
	"net/http"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"sync/atomic"
	"time"
)

// Keep both private keys in memory. Only the child needs the public root.
func certificate(host, path string) (tls.Certificate, error) {
	var pair tls.Certificate
	rootKey, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		return pair, err
	}
	now := time.Now()
	root := &x509.Certificate{SerialNumber: big.NewInt(1), NotBefore: now.Add(-time.Minute), NotAfter: now.Add(24 * time.Hour), IsCA: true, BasicConstraintsValid: true, KeyUsage: x509.KeyUsageCertSign}
	root.Subject.CommonName = "Temporary API test root"
	der, err := x509.CreateCertificate(rand.Reader, root, root, &rootKey.PublicKey, rootKey)
	if err != nil {
		return pair, err
	}
	if err = os.WriteFile(path, pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: der}), 0600); err != nil {
		return pair, err
	}
	key, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		return pair, err
	}
	leaf := &x509.Certificate{SerialNumber: big.NewInt(2), NotBefore: root.NotBefore, NotAfter: root.NotAfter, DNSNames: []string{host}, ExtKeyUsage: []x509.ExtKeyUsage{x509.ExtKeyUsageServerAuth}}
	leaf.Subject.CommonName = host
	signed, err := x509.CreateCertificate(rand.Reader, leaf, root, &key.PublicKey, rootKey)
	return tls.Certificate{Certificate: [][]byte{signed}, PrivateKey: key}, err
}

// Give net/http ownership of a single CONNECT tunnel, including keep-alive.
type tunnel struct {
	net.Conn
	accepted bool
}

func (t *tunnel) Accept() (net.Conn, error) {
	if t.accepted {
		return nil, net.ErrClosed
	}
	t.accepted = true
	return t.Conn, nil
}
func (t *tunnel) Close() error   { return nil }
func (t *tunnel) Addr() net.Addr { return t.LocalAddr() }

func wrap(args []string) int {
	if len(args) < 4 || args[2] != "--" || codes[args[1]] == 0 {
		fmt.Fprintln(os.Stderr, "Usage: bash run.sh wrap HOST 200|401|502|503 -- COMMAND [ARGS...]")
		return 2
	}
	host := strings.ToLower(args[0])
	u, err := url.Parse("https://" + host)
	if err != nil || host == "" || u.Hostname() != host || strings.ContainsAny(host, "*:/@?#") || net.ParseIP(host) != nil {
		fmt.Fprintln(os.Stderr, "Expected a DNS hostname only")
		return 2
	}
	code := codes[args[1]]
	dir, err := os.MkdirTemp("", "api-proxy-ca-")
	if err != nil {
		log.Print(err)
		return 1
	}
	defer os.RemoveAll(dir)
	ca := filepath.Join(dir, "ca.pem")
	cert, err := certificate(host, ca)
	if err != nil {
		log.Print(err)
		return 1
	}
	config := &tls.Config{Certificates: []tls.Certificate{cert}}
	var hits atomic.Int64
	matches := func(r *http.Request) bool {
		return strings.EqualFold((&url.URL{Host: r.Host}).Hostname(), host)
	}
	reply := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if !matches(r) {
			http.Error(w, "Outside test host", 403)
			return
		}
		hits.Add(1)
		respond(w, code)
	})
	mock := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodConnect || !matches(r) {
			reply.ServeHTTP(w, r)
			return
		}
		conn, _, err := w.(http.Hijacker).Hijack()
		if err != nil {
			return
		}
		if _, err = io.WriteString(conn, "HTTP/1.1 200 Connection Established\r\n\r\n"); err != nil {
			conn.Close()
			return
		}
		inner := &http.Server{Handler: reply, ReadHeaderTimeout: 10 * time.Second, IdleTimeout: 30 * time.Second, ErrorLog: log.New(io.Discard, "", 0)}
		inner.Serve(&tunnel{Conn: tls.Server(conn, config)})
	})
	listener, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		log.Print(err)
		return 1
	}
	server := &http.Server{Handler: mock, ReadHeaderTimeout: 10 * time.Second, ErrorLog: log.New(io.Discard, "", 0)}
	go server.Serve(listener)
	defer server.Close()
	proxy := "http://" + listener.Addr().String()
	cmd := exec.Command(args[3], args[4:]...)
	cmd.Stdin, cmd.Stdout, cmd.Stderr = os.Stdin, os.Stdout, os.Stderr
	cmd.Env = os.Environ()
	for _, name := range []string{"http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY"} {
		cmd.Env = append(cmd.Env, name+"="+proxy)
	}
	cmd.Env = append(cmd.Env, "no_proxy=localhost,127.0.0.1,::1", "NO_PROXY=localhost,127.0.0.1,::1")
	for _, name := range []string{"SSL_CERT_FILE", "CURL_CA_BUNDLE", "REQUESTS_CA_BUNDLE", "NODE_EXTRA_CA_CERTS"} {
		cmd.Env = append(cmd.Env, name+"="+ca)
	}
	err = cmd.Run()
	fmt.Fprintf(os.Stderr, "api-proxy: %d mocked request(s) for %s -> %d\n", hits.Load(), host, code)
	if exit, ok := err.(*exec.ExitError); ok {
		return exit.ExitCode()
	}
	if err != nil {
		log.Print(err)
		return 1
	}
	return 0
}
