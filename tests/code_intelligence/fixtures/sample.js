import { foo } from "./foo";
import bar from "bar";

export class Animal {
  speak(volume = 1) {
    return "noise";
  }
}

export function greet(name) {
  return "hi " + name;
}

function helper(x, y) {
  const result = x + y;
  greet("x");
  return result;
}

const VALUE = 42;
export { VALUE };
