// package httpserver
package httpserver

import "net/http"

func HearthzHandler() http.Handler {
	mux := http.NewServeMux()

	mux.HandleFunc("GET /hearthz", func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusOK)
		w.Write([]byte("ok\n"))
	})
	return mux
}
