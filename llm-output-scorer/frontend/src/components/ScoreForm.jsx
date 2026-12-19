import { useState } from "react";

const MAX = 10000;

export default function ScoreForm({ onSubmit, submitting }) {
  const [text, setText] = useState("");
  const [reference, setReference] = useState("");
  const blank = text.trim().length === 0;

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (!blank) onSubmit(text, reference);
      }}
    >
      <label htmlFor="text">Text to score</label>
      <textarea
        id="text"
        value={text}
        maxLength={MAX}
        rows={4}
        placeholder="I like you. I love you"
        onChange={(e) => setText(e.target.value)}
      />

      <label htmlFor="reference">
        Reference / source text <span className="muted">(optional, needed for the hallucination score)</span>
      </label>
      <textarea
        id="reference"
        value={reference}
        maxLength={MAX}
        rows={2}
        placeholder="The document the text should be consistent with"
        onChange={(e) => setReference(e.target.value)}
      />

      <div className="row">
        <button type="submit" disabled={blank || submitting}>
          {submitting ? "Scoring…" : "Score text"}
        </button>
        <span className="muted">
          {text.length.toLocaleString()} / {MAX.toLocaleString()}
        </span>
      </div>
    </form>
  );
}
