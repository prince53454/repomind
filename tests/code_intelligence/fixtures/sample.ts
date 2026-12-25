import { foo } from "./foo";
import bar from "bar";

export class Animal {
  species: string = "unknown";

  speak(volume: number = 1): string {
    return "noise";
  }
}

export function greet(name: string): string {
  return `hi ${name}`;
}

function helper(x: number, y: number): number {
  const result = x + y;
  greet("x");
  return result;
}

const VALUE: number = 42;
export { VALUE };
