// The fragment runs inside a function with ctx, client and data, as in the complete example.
package main

import (
	"context"
	"encoding/json/jsontext"
	"errors"
	"log"
	"os"
	"time"

	"github.com/centrifugal/gocent/v4"
)

var (
	_ = errors.As
	_ = log.Println
	_ = os.Getenv
	_ = time.Second
)

func example(ctx context.Context, client *gocent.Client, data jsontext.Value) error {
{{code}}
	return nil
}

func main() {}
