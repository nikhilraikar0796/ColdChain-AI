# Phase 4 — Agent Reliability, Conversation Management & Regression Testing



\## 1. Overview



Phase 4 develops the ColdChain-AI agent from a basic tool-calling workflow into a more reliable, stateful LangGraph application.



The implementation focuses on:



\- LangGraph agent orchestration.

\- Groq-powered LLM integration.

\- SQL Server and SOP retrieval tool integration.

\- Conversation memory and session isolation.

\- Current-turn evidence isolation.

\- Tool failure handling.

\- LLM rate-limit retry handling.

\- Evidence-based response generation.

\- Regression testing of agent and infrastructure components.



\## 2. Architecture



The agent workflow uses three primary graph nodes:



1\. \*\*Agent node:\*\* Receives the user's question and decides whether tools are required.

2\. \*\*Tool node:\*\* Executes selected SQL Server or SOP retrieval tools.

3\. \*\*Response node:\*\* Produces a final answer grounded in the evidence collected during the current turn.



The graph is compiled with a LangGraph checkpointer.



\### Technology stack



| Component | Technology |

|---|---|

| Agent orchestration | LangGraph |

| LLM provider | Groq |

| LLM integration | LangChain Groq |

| LLM model | openai/gpt-oss-120b |

| Database | Microsoft SQL Server |

| Database connectivity | pyodbc |

| SOP retrieval | Local vector store |

| Embeddings | sentence-transformers/all-MiniLM-L6-v2 |

| Embedding dimensions | 384 |

| Conversation checkpointing | LangGraph InMemorySaver |



\## 3. Agent tools



The agent integrates SQL Server and SOP retrieval tools.



\### SQL tools



\- `get\_telemetry\_overview`

\- `get\_tier2\_escalation\_candidates`

\- `get\_temperature\_review\_candidates`



These tools retrieve operational information from restricted semantic views.



The AI agent uses the restricted SQL login and does not require direct access to raw operational tables.



\### SOP retrieval tool



\- `search\_cold\_chain\_sop`



The SOP tool retrieves relevant sections from the local vector store.



Retrieval includes source metadata such as:



\- Source document.

\- Document version.

\- Effective date.

\- Section number.

\- Section title.

\- Similarity score.



A minimum similarity threshold of 0.38 is applied before retrieved sections are returned to the agent.



\## 4. Conversation memory



The LangGraph workflow maintains conversation state using a thread identifier.



Important implementation details:



\- Messages are accumulated using LangGraph's message-state mechanism.

\- Each conversation uses a separate thread identifier.

\- Previous conversation messages can provide context for follow-up questions.

\- Historical tool messages are excluded from the conversational context supplied to the LLM.

\- Current-turn tool messages remain available for evidence collection.



\### Session isolation



Separate thread identifiers prevent one session from retrieving another session's conversation checkpoint.



This behavior was tested using two independent sessions.



\### Checkpoint limitation



The current implementation uses `InMemorySaver`.



Consequently:



\- Conversation checkpoints remain available while the application process is running.

\- Different thread identifiers are isolated.

\- Checkpoints are not durable across application restarts.

\- Production deployment requires a persistent checkpoint backend, such as an appropriately configured database-backed LangGraph checkpointer.



\## 5. Current-turn evidence isolation



A critical reliability improvement is the separation of historical conversation context from current-turn evidence.



At the beginning of each turn, the workflow records `turn\_start\_index`.



The evidence collector processes only messages created during the current turn.



It collects successful tool results and excludes failed tool responses.



This prevents an earlier tool result from being incorrectly reused as fresh evidence for a later question.



The workflow maintains separate fields for:



\- SQL results.

\- SOP context.

\- Rule results.

\- Answer.

\- Sources.

\- Errors.



The `rule\_results` state field is available, but the Phase 3 deterministic rule engine should not be considered integrated into the agent workflow unless explicitly connected.



\## 6. Failure handling and retries



\### SQL and SOP tool failures



The implementation handles tool failures without treating failed operations as successful evidence.



Tested failure scenarios include:



\- Database connection failure.

\- SQL query execution failure.

\- SQL fetch failure.

\- Cursor and connection cleanup.

\- SOP vector-store failure.

\- Malformed SOP retrieval metadata.

\- Empty SOP retrieval results.



Failed tool messages are excluded from successful evidence collection.



\### LLM rate-limit handling



The Groq integration includes bounded retry handling.



The implementation supports:



\- A maximum of three LLM attempts.

\- Retry-After information when available.

\- Parsing of retry delays from rate-limit messages.

\- Exponential fallback delay.

\- A maximum retry delay of 60 seconds.

\- Propagation of failures after retry exhaustion.

\- No automatic retry for unrelated exception types.



\## 7. Evidence-based answer generation



The response node uses the current question, conversation context, successful tool evidence, and source metadata to generate the final answer.



The agent's instructions emphasize:



\- Do not invent shipment identifiers.

\- Do not assume missing cargo categories or port identities.

\- Do not claim that an SOP condition has been confirmed when required information is unavailable.

\- Do not present retrieval similarity scores as operational risk probabilities.

\- Do not claim that an action was executed when the agent only provided a recommendation.

\- Distinguish verified database results from missing or unavailable information.



\## 8. Regression testing



A total of 25 Phase 4 test modules were executed across three batches.



All 25 passed.



\### Batch 1 — Reliability and conversation management



1\. `test\_graph\_recursion`

2\. `test\_sql\_tool\_failures`

3\. `test\_sop\_tool\_failures`

4\. `test\_failed\_tool\_evidence`

5\. `test\_conversation\_memory`

6\. `test\_conversation\_context`

7\. `test\_turn\_evidence\_isolation`

8\. `test\_live\_conversation\_memory`



\### Batch 2 — Agent behavior and integrated workflows



9\. `test\_agent\_direct\_answer`

10\. `test\_agent\_evidence`

11\. `test\_agent\_evidence\_quality`

12\. `test\_agent\_temperature\_tool`

13\. `test\_agent\_tier2\_tool`

14\. `test\_agent\_tool\_calling`

15\. `test\_integrated\_agent`



\### Batch 3 — Infrastructure and SOP retrieval



16\. `test\_agent\_db\_connection`

17\. `test\_agent\_permissions`

18\. `test\_agent\_sql\_tools`

19\. `test\_groq\_connection`

20\. `test\_sop\_document\_loader`

21\. `test\_sop\_edge\_cases`

22\. `test\_sop\_embeddings`

23\. `test\_sop\_relevance\_filter`

24\. `test\_sop\_retrieval`

25\. `test\_sop\_tool`



\### Additional retry tests



The separate `tests/test\_llm\_retry.py` suite was also executed successfully.



\### Important validation results



\- SQL Server connection succeeded.

\- Restricted agent login was verified.

\- 32,065 telemetry records were accessible.

\- Raw-table access was blocked for the restricted account.

\- Unauthorized data modification permissions were not granted.

\- Groq model connectivity succeeded.

\- SOP embeddings were generated with 384 dimensions.

\- SOP retrieval and relevance filtering tests passed.

\- Live conversation memory and session isolation tests passed.

\- Integrated SQL-only, SOP-only, and combined workflows passed.



\## 9. Known limitations



1\. Conversation checkpoints are stored in process memory and are not durable across restarts.

2\. Production-grade persistent conversation storage has not yet been implemented.

3\. The Phase 3 deterministic rule engine is not yet connected to the agent's tool list.

4\. The source dataset does not contain all business attributes required to evaluate every SOP condition.

5\. The agent provides recommendations based on available evidence; it does not directly execute logistics operations.



\## 10. Phase 4 completion criteria



| Area | Status |

|---|---|

| LangGraph orchestration | Passed |

| Groq integration | Passed |

| SQL tool integration | Passed |

| SOP retrieval integration | Passed |

| Conversation memory | Passed |

| Session isolation | Passed |

| Current-turn evidence isolation | Passed |

| Tool failure handling | Passed |

| LLM retry handling | Passed |

| Evidence-based response generation | Passed |

| Regression testing | 25/25 modules passed |

| Persistent checkpoint storage | Not implemented |



\## 11. Conclusion



Phase 4 establishes a tested, stateful, evidence-oriented ColdChain-AI agent.



The implementation demonstrates agent orchestration, restricted database access, local SOP retrieval, conversation management, failure handling, and regression testing.



Persistent checkpoint storage and deterministic rule-engine integration remain explicit future engineering tasks rather than completed capabilities.