package demo

import (
	"fmt"
	"strings"
)

type Animal struct {
	Species string
}

func (a *Animal) Speak(volume int) string {
	return "noise"
}

func Greet(name string) string {
	return "hi " + name
}

func helper(x, y int) int {
	result := x + y
	Greet("x")
	fmt.Println(result)
	return result
}

var Value = 42
const Max = 10
