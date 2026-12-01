// Stand-in for an LLM streaming API: yields the answer as small text chunks, as fast as possible.
export const ANSWER_WORDS = Array.from({ length: 60 }, (_, i) => `w${i}`);

export async function* generate(prompt) {
  for (const w of ANSWER_WORDS) {
    yield w + ' ';
  }
}
