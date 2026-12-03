// The gateway gives individually issued client certificates distinct cache roles.
package main

import (
	"crypto/sha256"
	"crypto/tls"
	"crypto/x509"
	"encoding/hex"
	"flag"
	"log"
	"net/http"
	"net/http/httputil"
	"net/url"
	"os"
	"regexp"
	"time"
)

var objectPath = regexp.MustCompile(`^/release-v1/[a-z0-9][a-z0-9._-]{0,80}/(ac|cas)/[0-9a-f]{64}$`)

func gateway(proxy http.Handler, reader, writer string) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Cache-Control", "private, no-store")
		if r.TLS == nil || len(r.TLS.VerifiedChains) == 0 {
			http.Error(w, "identity required", http.StatusUnauthorized)
			return
		}
		cert := r.TLS.VerifiedChains[0][0]
		digest := sha256.Sum256(cert.Raw)
		fingerprint := hex.EncodeToString(digest[:])
		if fingerprint != reader && fingerprint != writer {
			http.Error(w, "unknown cache identity", http.StatusForbidden)
			return
		}
		if r.URL.RawPath != "" || r.URL.RawQuery != "" || !objectPath.MatchString(r.URL.Path) {
			http.NotFound(w, r)
			return
		}
		switch r.Method {
		case http.MethodGet, http.MethodHead:
		case http.MethodPut:
			if fingerprint != writer {
				http.Error(w, "read-only cache identity", http.StatusForbidden)
				return
			}
			r.Body = http.MaxBytesReader(w, r.Body, 512<<20)
		default:
			http.Error(w, "unsupported method", http.StatusMethodNotAllowed)
			return
		}
		proxy.ServeHTTP(w, r)
	}
}

func main() {
	listen := flag.String("listen", "127.0.0.1:19443", "HTTPS listener")
	upstream := flag.String("backend", "http://127.0.0.1:19081", "Bazel AC/CAS loopback backend")
	caFile := flag.String("ca", "", "PEM client CA")
	cert := flag.String("cert", "", "PEM server certificate")
	key := flag.String("key", "", "PEM server private key")
	reader := flag.String("reader", "", "SHA-256 of permitted reader certificate DER")
	writer := flag.String("writer", "", "SHA-256 of permitted writer certificate DER")
	flag.Parse()
	hexDigest := regexp.MustCompile(`^[0-9a-f]{64}$`)
	if *reader == *writer || !hexDigest.MatchString(*reader) || !hexDigest.MatchString(*writer) {
		log.Fatal("distinct reader and writer certificate fingerprints are required")
	}
	ca, err := os.ReadFile(*caFile)
	if err != nil {
		log.Fatal(err)
	}
	roots := x509.NewCertPool()
	if !roots.AppendCertsFromPEM(ca) {
		log.Fatal("invalid CA")
	}
	dest, err := url.Parse(*upstream)
	if err != nil || dest.Scheme != "http" || dest.Hostname() != "127.0.0.1" {
		log.Fatal("cache backend must be on loopback")
	}
	proxy := httputil.NewSingleHostReverseProxy(dest)
	server := &http.Server{
		Addr: *listen, Handler: gateway(proxy, *reader, *writer),
		ReadHeaderTimeout: 10 * time.Second,
		TLSConfig: &tls.Config{MinVersion: tls.VersionTLS12, ClientAuth: tls.RequireAndVerifyClientCert,
			ClientCAs: roots},
	}
	log.Fatal(server.ListenAndServeTLS(*cert, *key))
}
