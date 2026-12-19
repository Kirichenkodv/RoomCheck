// package main
package main

import (
	"fmt"
	"log"
	"net/http"

	"github.com/Kirichenkodv/RoomCheck/internal/httpserver"
)

func main() {
	fmt.Println("start app RoomCheck")
	err := http.ListenAndServe(":8080", httpserver.HearthzHandler())
	if err != nil {
		log.Fatal(err.Error())
	}
}
