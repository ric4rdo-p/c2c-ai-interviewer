"""Run locally with streamlit run backend/answer_evaluation_demo.py."""

import json
import os
from dataclasses import dataclass

import streamlit as st
from httpx2 import Request, Response
from openai import DefaultHttpxClient

from answer_evaluation import (
    MAX_FOLLOW_UPS,
    MAX_INTERVIEWER_TURNS,
    AnswerEvaluation,
    EvaluationError,
    FollowUpDecision,
    QuestionType,
    create_groq_client,
    evaluate_answer,
    generate_follow_up_question,
    select_follow_up,
)
from app.privacy.redaction import redact


@dataclass
class ApiCall:
    phase: str
    request: dict[str, object]
    status_code: int | None = None
    response: dict[str, object] | None = None


def show_evaluation(result: AnswerEvaluation) -> None:
    glow, grow = st.columns(2)
    glow.markdown("**Glow**")
    glow.text(result.glow or "No specific strength identified.")
    grow.markdown("**Grow**")
    grow.text(result.grow)

    st.subheader("Answer analysis")
    st.write(f"Off-topic · {'Yes' if result.off_topic else 'No'}")
    st.write(f"Vague · {'Yes' if result.vague else 'No'}")
    st.text(result.answer_quality_reason)
    with st.expander("Expected elements and supporting quotes"):
        st.json(
            {
                "addressed": result.expected_elements_addressed,
                "missing": result.expected_elements_missing,
                "quotes": result.quotes,
            }
        )

    st.subheader("Rubric scores")
    st.table(
        [
            {
                "Dimension": name.replace("_", " ").capitalize(),
                "Score": str(grade.score) if grade.score is not None else "Insufficient evidence",
                "Evidence": grade.evidence or "—",
                "Rationale": grade.rationale,
            }
            for name, grade in result.rubric
        ]
    )

    st.subheader("STAR")
    if result.star is None:
        st.write("STAR does not apply to this question.")
    else:
        star = result.star
        st.text(f"{star.score}/4 · {star.feedback}")
        st.table(
            [
                {
                    "Component": name.capitalize(),
                    "Text": component.text or "—",
                    "Assessment": (
                        "Missing"
                        if component.text is None
                        else "Weak"
                        if component.weak
                        else "Adequate"
                    ),
                    "Feedback": component.feedback,
                }
                for name in ("situation", "task", "action", "result")
                for component in (getattr(star, name),)
            ]
        )

    with st.expander("Full validated evaluation"):
        st.json(result.model_dump(mode="json"), expanded=2)


def show_follow_up(
    decision: FollowUpDecision, wording: str | None, wording_error: EvaluationError | None
) -> None:
    st.subheader(decision.action.replace("_", " ").capitalize())
    st.text(decision.reason)
    if decision.target:
        st.text(f"Target · {decision.target}")
    if wording:
        st.markdown("**Interviewer question**")
        st.text(wording)
    elif wording_error:
        st.error(f"{wording_error.kind} · {wording_error}")
    else:
        st.caption("No wording call was needed.")
    with st.expander("Python decision"):
        st.json(decision.model_dump(mode="json"))


def show_trace(calls: list[ApiCall]) -> None:
    st.caption("This trace shows the redacted request and the response body.")
    if not calls:
        st.write("No API request was sent.")
    for number, call in enumerate(calls, start=1):
        status = f"HTTP {call.status_code}" if call.status_code is not None else "No HTTP response"
        with st.expander(f"{number}. {call.phase} · {status}", expanded=True):
            request_tab, response_tab = st.tabs(["Request", "Response"])
            with request_tab:
                st.json(call.request, expanded=2)
            with response_tab:
                if call.response is not None:
                    st.json(call.response, expanded=1)
                else:
                    st.write("No successful response body is available.")


def main() -> None:
    st.set_page_config(page_title="HireWheel Evaluation", layout="wide")
    st.title("HireWheel Evaluation")
    st.caption("Live answer evaluation and follow-up selection with Groq.")

    with st.sidebar:
        st.header("Groq connection")
        api_key = (
            st.text_input(
                "Groq API key",
                type="password",
                key="groq_api_key",
                help="Uses GROQ_API_KEY when left blank.",
            ).strip()
            or os.getenv("GROQ_API_KEY", "").strip()
        )
        st.caption("Use fictional answers. Text is redacted locally before it is sent to Groq.")
        st.header("Already sent")
        interviewer_turns = st.number_input(
            "Interviewer turns", min_value=0, max_value=MAX_INTERVIEWER_TURNS, value=1
        )
        follow_ups_asked = st.number_input(
            "Follow-ups on this question", min_value=0, max_value=MAX_FOLLOW_UPS, value=0
        )

    with st.form("evaluation"):
        question_type: QuestionType = st.selectbox("Question type", ["behavioral", "technical"])
        question = st.text_input(
            "Interview question", value="Tell me about a time you fixed a problem on a team."
        )
        answer = st.text_area(
            "Candidate answer",
            value=(
                "During a class demo, our game froze when nobody entered a name. "
                "I was responsible for getting the demo running. I reproduced the bug, "
                "added a check for empty input, and asked a teammate to test the change."
            ),
            height=160,
        )
        criteria_text = st.text_area(
            "Expected elements",
            value="Describes their own contribution\nExplains how the demo turned out",
            help="Optional. Enter one per line.",
        )
        context = st.text_area(
            "Context", help="Optional. Include prior questions or relevant code."
        )
        apply_star = st.checkbox("Use STAR for behavioral questions", value=True)
        submitted = st.form_submit_button("Evaluate answer", type="primary")

    if not submitted:
        return
    if not api_key or not question.strip():
        st.error("Enter a Groq API key and an interview question.")
        return

    safe_inputs = [
        redact(text, kind="answer") for text in (question, answer, criteria_text, context)
    ]
    if any(value.status != "ok" for value in safe_inputs):
        st.error("Local redaction failed. Check that the spaCy model is installed, then try again.")
        return
    question, answer, criteria_text, context = (value.text for value in safe_inputs)

    calls: list[ApiCall] = []

    def record_request(request: Request) -> None:
        body = json.loads(request.content)
        body["messages"][1]["content"] = json.loads(body["messages"][1]["content"])
        output_name = body["response_format"]["json_schema"]["name"]
        phase = "Evaluation" if output_name == "AnswerEvaluation" else "Follow-up wording"
        calls.append(ApiCall(phase, body))

    def record_response(response: Response) -> None:
        calls[-1].status_code = response.status_code
        if response.is_success:
            response.read()
            calls[-1].response = response.json()

    evaluation_tab, follow_up_tab, trace_tab = st.tabs(["Evaluation", "Follow-up", "API trace"])
    result = decision = wording = wording_error = None
    try:
        with st.spinner("Evaluating with Groq…"):
            with create_groq_client(
                api_key=api_key,
                http_client=DefaultHttpxClient(
                    event_hooks={"request": [record_request], "response": [record_response]},
                    follow_redirects=False,
                    timeout=90.0,
                ),
            ) as client:
                result = evaluate_answer(
                    question,
                    answer,
                    question_type,
                    [line.strip() for line in criteria_text.splitlines() if line.strip()],
                    context=context,
                    star_applicable=apply_star,
                    client=client,
                )
                decision = select_follow_up(
                    result, interviewer_turns=interviewer_turns, follow_ups_asked=follow_ups_asked
                )
                wording = generate_follow_up_question(
                    decision,
                    question,
                    answer,
                    context=context,
                    client=client,
                )
    except EvaluationError as error:
        if result is None:
            evaluation_tab.error(f"{error.kind} · {error}")
        else:
            wording_error = error

    if result is not None:
        with evaluation_tab:
            show_evaluation(result)
    with follow_up_tab:
        if decision is None:
            st.write("A validated evaluation is required to select an action.")
        else:
            show_follow_up(decision, wording, wording_error)
    with trace_tab:
        show_trace(calls)


if __name__ == "__main__":
    main()
