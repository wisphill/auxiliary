// Generate a temporary build overlay for the caller's Go toolchain.
package main

import (
	"encoding/json"
	"log"
	"os"
	"path/filepath"
	"regexp"
	"strings"
)

func main() {
	root, dir, host, code := os.Args[1], os.Args[2], os.Args[3], os.Args[4]
	if !regexp.MustCompile(`^[a-zA-Z0-9-]+(\.[a-zA-Z0-9-]+)*$`).MatchString(host) || !regexp.MustCompile(`^(200|401|502|503|rule)$`).MatchString(code) {
		log.Fatal("Expected a hostname and status 200, 401, 502 or 503")
	}
	path := filepath.Join(root, "src", "net", "http", "transport.go")
	data, err := os.ReadFile(path)
	if err != nil {
		log.Fatal(err)
	}
	const start = "func (t *Transport) roundTrip(req *Request)"
	src := string(data)
	idx := strings.Index(src, start)
	if idx < 0 || !strings.Contains(src, "import (") {
		log.Fatal("Unsupported Go HTTP transport")
	}
	offset := strings.Index(src[idx:], "{")
	if offset < 0 {
		log.Fatal("Missing transport function body")
	}
	idx += offset + 1
	src = src[:idx] + mock + src[idx:]
	src = strings.Replace(src, "import (", "import apiProxyOS \"os\"\nimport (", 1)
	dst := filepath.Join(dir, "transport.go")
	if err := os.WriteFile(dst, []byte(src), 0600); err != nil {
		log.Fatal(err)
	}
	if err := json.NewEncoder(os.Stdout).Encode(map[string]map[string]string{"Replace": {path: dst}}); err != nil {
		log.Fatal(err)
	}
}

const mock = `
 if req != nil && req.URL != nil && (req.URL.Scheme=="https" || req.URL.Scheme=="http") {
  host:=apiProxyOS.Getenv("AUX_MOCK_HOST")
  if host!="" && strings.EqualFold(req.URL.Hostname(),host) {
   value:=apiProxyOS.Getenv("AUX_MOCK_STATUS")
   if value=="rule" {
    data,err:=apiProxyOS.ReadFile(apiProxyOS.Getenv("AUX_RULE_FILE"))
    if apiProxyOS.IsNotExist(err) {return t.auxOriginalRoundTrip(req)}
    if err!=nil {if req.Body!=nil {req.Body.Close()};return nil,err}
    value=strings.TrimSpace(string(data))
   }
   if req.Body!=nil {defer req.Body.Close()}
   if err:=req.Context().Err();err!=nil{return nil,err}
   code:=map[string]int{"200":200,"401":401,"502":502,"503":503}[value]
   if code==0 {return nil,fmt.Errorf("invalid AUX_MOCK_STATUS")}
   body:=fmt.Sprintf("{\"status\":%d,\"message\":%q}\n",code,StatusText(code))
   if req.Method=="HEAD" {body=""}
   fmt.Fprintf(apiProxyOS.Stderr,"api-proxy: mocked %s -> %d\n",host,code)
   return &Response{
    Request:req,StatusCode:code,Status:fmt.Sprintf("%d %s",code,StatusText(code)),
    Proto:"HTTP/1.1",ProtoMajor:1,ProtoMinor:1,
    Header:Header{"Content-Type":{"application/json"},"Cache-Control":{"no-store"}},
    Body:io.NopCloser(strings.NewReader(body)),ContentLength:int64(len(body)),
   },nil
  }
 }
 return t.auxOriginalRoundTrip(req)
}
func (t *Transport) auxOriginalRoundTrip(req *Request) (_ *Response, err error) {
`
