# JobMate AI --- Product Requirements Document (PRD)

**Version:** 1.1\
**Status:** MVP specification\
**Document date:** 14 December 2026\
**Product type:** AI-powered career assistant and mock-interview
platform\
**Primary audience:** Fresh graduates and early-career candidates
preparing for Generative AI / software engineering roles

------------------------------------------------------------------------

## 1. Product Overview

### 1.1 Product summary

JobMate AI is an AI-powered career assistant that helps candidates
discover relevant job opportunities, understand how well their skills
match a job description, prepare tailored application materials, track
application progress, and practise interviews with an AI interviewer.

The product combines two major capabilities:

1.  **AI Career Assistant**
    -   Finds relevant job opportunities from permitted sources.
    -   Compares a candidate profile and resume with job descriptions.
    -   Explains skill gaps and role fit.
    -   Generates tailored cover letters and application-answer drafts.
    -   Tracks applications and sends email notifications for important
        status changes.
    -   Requires user approval before submitting an application.
2.  **AI Interviewer**
    -   Creates role-specific mock interviews.
    -   Asks technical, conceptual, project, and behavioural questions.
    -   Supports text responses and optional browser speech input where
        available.
    -   Evaluates answers and provides actionable feedback.
    -   Produces a final performance report and tracks improvement over
        time.

The product also includes a public marketing landing page, account
authentication, and a public demo that visitors can try without creating
an account.

### 1.2 Product vision

Make high-quality job preparation more accessible by giving candidates
one place to discover opportunities, prepare stronger applications,
practise interviews, and understand what to improve.

### 1.3 Target users

-   Fresh graduates applying for their first software or Generative AI
    role.
-   Entry-level Python, AI/ML, and Generative AI candidates.
-   Candidates who need structured interview practice.
-   Job seekers who want to organise applications and follow-ups.

### 1.4 Primary user problem

Candidates often manage job discovery, resume tailoring, application
tracking, interview practice, and feedback across disconnected tools.
This is time-consuming and makes it difficult to understand which skills
need improvement.

### 1.5 Product goals

-   Reduce repetitive work involved in preparing job applications.
-   Help candidates prioritise roles that match their actual skills.
-   Improve interview readiness through repeated, personalised practice.
-   Keep application activity and interview performance in one
    dashboard.
-   Demonstrate a complete, practical Generative AI application suitable
    for a developer portfolio.

### 1.6 Non-goals

The MVP will not:

-   Guarantee a job, interview, or shortlist.
-   Submit applications to every job site automatically.
-   Bypass CAPTCHAs, authentication controls, rate limits, or website
    restrictions.
-   Scrape websites or automate actions where the source's terms do not
    permit it.
-   Impersonate the candidate or invent qualifications, work history, or
    project experience.
-   Record or store webcam video by default.
-   Promise unlimited, permanently free AI inference or uninterrupted
    24/7 execution.

------------------------------------------------------------------------

## 2. Product Scope and Modules

  -----------------------------------------------------------------------
  Module                  Description             MVP priority
  ----------------------- ----------------------- -----------------------
  Landing page            Public product          P0
                          introduction and        
                          navigation              

  Authentication          Sign up, login, logout, P0
                          password reset          

  Public demo             Try core features       P0
                          without registration    

  Candidate profile       Store skills,           P0
                          education, projects,    
                          preferences, resume     

  Job discovery           Find roles from         P0
                          permitted sources       

  Resume-job matching     Score and explain       P0
                          candidate/job fit       

  Application assistant   Draft tailored          P0
                          application content     

  Application tracker     Track status and        P0
                          history                 

  Email notifications     Notify about            P1
                          application and         
                          interview events        

  AI interviewer          Conduct role-specific   P0
                          mock interviews         

  Interview reports       Score answers and       P0
                          summarise improvement   
                          areas                   

  Analytics               Track applications and  P1
                          interview progress      

  Voice interaction       Optional speech input   P2
                          and text-to-speech      

  Admin/operations        Usage, errors, quotas,  P1
                          and abuse monitoring    
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## 3. User Roles and Permissions

### 3.1 Guest visitor

A guest can:

-   View the landing page.
-   Open the public demo.
-   Use sample candidate and job data.
-   Generate a limited resume-job match.
-   Preview an application draft.
-   Complete a short mock interview.
-   View a sample interview report.

A guest cannot:

-   Access another visitor's demo session.
-   Access authenticated user data.
-   Submit a real job application.
-   connect a personal job-board account.
-   Upload a private resume in the public demo.
-   View private application history.

### 3.2 Registered user

A registered user can:

-   Create and edit a candidate profile.
-   Upload and manage their resume.
-   Configure job preferences.
-   Discover and save jobs.
-   Generate application drafts.
-   Approve or reject an application submission step.
-   Track application statuses.
-   Receive email notifications.
-   Start and review mock interviews.
-   View personal analytics and history.

### 3.3 Administrator

An administrator may:

-   Monitor service health and usage.
-   Review error and quota metrics.
-   Manage demo limits and feature flags.
-   Disable abusive sessions.
-   Review operational logs that do not expose unnecessary resume or
    answer content.

Administrative access must be restricted and audited.

------------------------------------------------------------------------

## 4. Landing Page Requirements

### 4.1 Route

`/`

### 4.2 Purpose

Explain the product clearly and guide visitors to either create an
account or try the public demo.

### 4.3 Required sections

1.  **Navigation bar**
    -   Product logo/name: JobMate AI.
    -   Links: Features, How It Works, Technology.
    -   Login button.
    -   Get Started button.
    -   Try Demo button.
2.  **Hero section**
    -   Headline: "Your AI-powered career companion."
    -   Supporting copy describing job preparation and interview
        practice.
    -   Primary CTA: "Try Live Demo".
    -   Secondary CTA: "Create Free Account".
    -   Product dashboard preview or illustration.
3.  **Features**
    -   AI job discovery.
    -   Resume and job-description matching.
    -   Application draft generation.
    -   AI mock interviews.
    -   Interview feedback and analytics.
    -   Application status tracking.
4.  **How it works**
    -   Create a profile or try the demo.
    -   Find a relevant role.
    -   Prepare an application.
    -   Practise an interview.
    -   Review feedback and improve.
5.  **Technology section**
    -   Python.
    -   LangGraph.
    -   Gemini API or another configured LLM provider.
    -   FastAPI.
    -   Streamlit or the selected frontend framework.
    -   Supabase.
    -   GitHub Actions.
6.  **Footer**
    -   About.
    -   Documentation / GitHub repository.
    -   Privacy policy.
    -   Terms of use.
    -   Contact.

### 4.4 Acceptance criteria

-   The landing page works on desktop and mobile.
-   All navigation links lead to valid routes.
-   The demo CTA opens `/demo`.
-   The login CTA opens `/login`.
-   No private user information appears on the public page.

------------------------------------------------------------------------

## 5. Authentication Requirements

### 5.1 Routes

-   `/signup`
-   `/login`
-   `/forgot-password`
-   `/reset-password`
-   `/dashboard`

### 5.2 Authentication provider

Use Supabase Auth for the MVP.

### 5.3 Sign-up

Required fields:

-   Name.
-   Email address.
-   Password.
-   Password confirmation.

Requirements:

-   Validate email format.
-   Enforce reasonable password requirements.
-   Display useful validation and provider errors.
-   Verify email when supported/configured.
-   Create the user's profile after successful registration.

### 5.4 Login

-   Authenticate with email and password.
-   Show clear invalid-credential errors.
-   Provide a password-reset link.
-   Redirect authenticated users to `/dashboard`.

### 5.5 Logout

-   End the authenticated session.
-   Clear client-side private state.
-   Redirect to the landing page.

### 5.6 Security requirements

-   Use Supabase Row Level Security (RLS) on user-owned tables.
-   Every user-owned record must include an owner identifier.
-   Enforce ownership on the server/database, not only in the UI.
-   Never expose the Supabase service-role key in browser code.
-   Store secrets in deployment environment variables.
-   Protect authenticated routes.
-   Do not log passwords, access tokens, or full secret values.

------------------------------------------------------------------------

## 6. Public Demo Requirements

### 6.1 Route

`/demo`

### 6.2 Purpose

Let a recruiter, interviewer, or visitor experience the product without
creating an account.

The public demo should be the quickest way to understand the product's
value.

### 6.3 Guest access and email

-   No registration or login is required.
-   Ask for a visitor email only if it is needed for the demo experience
    or sending a requested report.
-   Explain why the email is requested and obtain consent before sending
    messages.
-   Do not treat an email address as proof of identity or as an
    authentication credential.
-   Do not expose the entered email to other sessions.
-   Provide a way to continue with a sample session if an email is not
    essential.

### 6.4 Demo experience

Use fictional, clearly labelled sample data, for example:

-   Candidate: Alex Developer.
-   Target role: Junior Generative AI Engineer.
-   Sample resume: fictional skills, education, and projects.
-   Sample job description: fictional company and job listing.

The demo should contain the following steps:

#### Step A --- Candidate overview

-   Display the fictional candidate profile.
-   Show sample skills, education, and projects.
-   Explain that this is sample data.

#### Step B --- Resume-job matching

-   Select a sample job description.
-   Analyse skill overlap.
-   Produce a match score with a clear explanation.
-   Identify matching skills.
-   Identify missing or weakly evidenced skills.
-   Recommend practical improvements.

#### Step C --- Application draft

-   Generate a tailored cover-letter or application-answer draft.
-   Use only information in the sample profile and job description.
-   Label the output as an AI-generated draft.
-   Do not submit a real application.

#### Step D --- Mock interview

-   Select a target role or use the sample role.
-   Ask approximately 3--5 questions in the public demo.
-   Include a mix of technical and behavioural questions.
-   Accept text answers.
-   Offer browser speech input only when supported.
-   Provide feedback after each answer or at the end.

#### Step E --- Demo report

Show:

-   Overall sample interview score.
-   Communication feedback.
-   Technical accuracy.
-   Relevance to the question.
-   Strengths.
-   Improvement areas.
-   Suggested next learning topics.

### 6.5 Demo isolation and abuse protection

-   Create a separate demo session identifier for each visitor.
-   Keep demo data isolated from registered-user data.
-   Use short-lived sessions and automatically expire them.
-   Apply per-IP/session rate limits where appropriate.
-   Limit the number of AI requests per demo session.
-   Limit interview length and answer size.
-   Do not allow demo sessions to trigger job submissions or email
    campaigns.
-   Avoid collecting private resumes or sensitive personal data in the
    public demo.
-   If the AI provider quota is exhausted, show a clearly labelled
    sample response rather than pretending a live model call succeeded.

### 6.6 Demo acceptance criteria

-   A visitor can use the demo without registering.
-   A visitor can complete the sample matching and interview flow.
-   One visitor cannot access another visitor's session.
-   Demo actions cannot create real applications.
-   Demo quotas and limits are enforced server-side.
-   The UI clearly distinguishes live AI output from fallback sample
    output.

------------------------------------------------------------------------

## 7. Candidate Profile and Resume Management

### 7.1 Profile fields

-   Full name.
-   Email.
-   Phone (optional).
-   Location (optional).
-   Professional summary.
-   Education.
-   Skills.
-   Projects.
-   Certifications (optional).
-   Experience (optional).
-   Preferred job titles.
-   Preferred locations.
-   Work mode preference.
-   Experience level.
-   Minimum/maximum salary preference (optional).

### 7.2 Resume upload

Supported initial formats:

-   PDF.
-   DOCX.
-   TXT.

Requirements:

-   Validate file type and size.
-   Store files in private storage.
-   Associate each file with the authenticated user.
-   Parse text for profile extraction.
-   Allow the user to review and correct extracted details.
-   Do not silently overwrite user-confirmed profile information.
-   Provide delete and replace actions.

### 7.3 Resume parsing

Extract:

-   Contact details.
-   Summary.
-   Education.
-   Skills.
-   Projects.
-   Work experience.
-   Certifications.

The parser must preserve uncertainty. If information is unclear, request
user confirmation instead of inventing it.

------------------------------------------------------------------------

## 8. Job Discovery Agent

### 8.1 Purpose

Find potentially relevant jobs from sources that permit the intended
access and use.

### 8.2 Permitted source strategy

Prefer, in order:

1.  Official job-board APIs.
2.  Public job feeds with permitted usage.
3.  Company career pages that permit automated retrieval.
4.  User-provided job URLs or job descriptions.

Do not use unauthorised scraping, stealth browser automation, cookie
injection, CAPTCHA bypass, or techniques intended to evade platform
restrictions.

### 8.3 Job fields

-   Source.
-   External job identifier.
-   Job title.
-   Company.
-   Location.
-   Work mode.
-   Job description.
-   Required skills.
-   Experience level.
-   Employment type.
-   Salary range, when available.
-   Original job URL.
-   Date discovered.
-   Last verified date.

### 8.4 Discovery workflow

1.  Load the user's job preferences.
2.  Query configured permitted sources.
3.  Normalise the returned job data.
4.  Remove duplicates using source and external identifier or a stable
    URL.
5.  Check whether the job is still available when possible.
6.  Calculate relevance against the candidate profile.
7.  Save relevant opportunities.
8.  Notify the user according to their notification settings.

### 8.5 Relevance scoring

The score should be explainable and based on factors such as:

-   Required skill overlap.
-   Preferred job title.
-   Experience level.
-   Location/work mode.
-   Candidate's stated preferences.

Do not present a score as a guarantee of recruiter selection.

------------------------------------------------------------------------

## 9. Resume and Job Description Matching

### 9.1 Inputs

-   Candidate profile and resume text.
-   Job title.
-   Job description.
-   Required and preferred skills.

### 9.2 Outputs

-   Overall match score.
-   Matching skills.
-   Missing skills.
-   Skills that need stronger evidence.
-   Relevant candidate projects.
-   Resume improvement suggestions.
-   Recommendation to apply, review, or deprioritise.

### 9.3 Requirements

-   Use structured output validated against a schema.
-   Explain the reason behind each major recommendation.
-   Never add skills or experience the candidate does not have.
-   Distinguish between a skill being absent from the resume and the
    candidate definitely not having that skill.
-   Allow the user to correct the analysis.

------------------------------------------------------------------------

## 10. Application Assistant

### 10.1 Purpose

Prepare high-quality application materials while keeping the candidate
in control of the final submission.

### 10.2 Draft generation

Generate:

-   Tailored cover letter.
-   Short application message.
-   Answers to job-specific questions.
-   Relevant project highlights.
-   Resume tailoring suggestions.

### 10.3 Application workflow

1.  User selects a saved job.
2.  System analyses job requirements.
3.  System creates application drafts.
4.  User reviews and edits drafts.
5.  User confirms that the information is accurate.
6.  User follows the official application link or an explicitly
    permitted submission integration.
7.  System records the outcome and timestamp.

### 10.4 Approval requirement

The MVP must require explicit user approval before submitting an
application.

The system must not submit an application using fabricated information
or without the user's review.

### 10.5 Application status values

-   Discovered.
-   Saved.
-   Drafting.
-   Ready for review.
-   Applied.
-   Assessment.
-   Interview.
-   Offer.
-   Rejected.
-   Withdrawn.
-   Unknown.

Allow manual status updates. Automated status detection may be added
only through authorised email integrations or permitted source
integrations.

------------------------------------------------------------------------

## 11. Email Notifications

### 11.1 Notification events

-   New relevant job discovered (optional).
-   Application draft ready for review.
-   Application marked as submitted.
-   Interview invitation detected through an authorised integration or
    entered by the user.
-   Interview date approaching.
-   Important application status change.
-   Weekly activity summary (optional).

### 11.2 Notification content

Each email should include:

-   Clear subject.
-   Event type.
-   Job title and company, when relevant.
-   Event date.
-   A link to the relevant JobMate AI page.
-   A concise explanation of the next action.

### 11.3 Email provider

Use a provider with a free tier or a user-authorised Gmail integration.
Free-tier availability, sending limits, and verification requirements
may change.

### 11.4 Reliability

-   Store notification delivery status.
-   Retry transient failures with bounded retries.
-   Avoid sending duplicate notifications for the same event.
-   Respect user preferences and unsubscribe controls.

------------------------------------------------------------------------

## 12. AI Interviewer

### 12.1 Purpose

Simulate a role-specific interview and provide structured, useful
feedback.

### 12.2 Interview configuration

The user can choose:

-   Target role.
-   Experience level.
-   Interview type.
-   Number of questions.
-   Difficulty.
-   Focus topics.

Interview types:

-   Technical.
-   Generative AI fundamentals.
-   Python.
-   Machine Learning / Deep Learning fundamentals.
-   RAG and vector databases.
-   Project discussion.
-   Behavioural.
-   Mixed interview.

### 12.3 Interview flow

1.  User starts a new interview.
2.  System loads the candidate profile and selected role.
3.  Interview agent creates an interview plan.
4.  Interviewer asks one question at a time.
5.  User submits an answer.
6.  Evaluator scores the answer and provides feedback.
7.  Interviewer may ask a relevant follow-up question.
8.  Interview continues until the configured question count is reached.
9.  System generates a final report.
10. User can review past interviews and improvement trends.

### 12.4 Question generation

Questions should be:

-   Relevant to the selected role.
-   Appropriate for the candidate's experience level.
-   Clear and unambiguous.
-   Varied across configured topics.
-   Grounded in the candidate's actual projects when project context is
    available.

### 12.5 Answer evaluation

Evaluate each answer on a configurable rubric:

  -----------------------------------------------------------------------
  Dimension                           What it measures
  ----------------------------------- -----------------------------------
  Correctness                         Technical or conceptual accuracy

  Relevance                           Whether the answer addresses the
                                      question

  Clarity                             Structure and ease of understanding

  Depth                               Appropriate level of detail

  Practical understanding             Ability to connect concepts to
                                      implementation

  Communication                       Concise and understandable
                                      explanation
  -----------------------------------------------------------------------

Use a consistent score scale, such as 1--5, and explain each score.

### 12.6 Feedback format

For every answer, provide:

-   What was good.
-   What was incorrect or missing.
-   How to improve.
-   A stronger example answer.
-   Suggested follow-up topic.

The example answer must be presented as a learning aid, not as a claim
about what the candidate said.

### 12.7 Final interview report

Include:

-   Role and interview date.
-   Questions completed.
-   Overall score.
-   Category scores.
-   Strongest areas.
-   Improvement areas.
-   Repeated mistakes or knowledge gaps.
-   Suggested study plan.
-   Recommended next practice session.

### 12.8 Voice and video

MVP:

-   Text input is mandatory.
-   Browser speech recognition may be offered when supported.
-   Provide text input as a fallback.
-   Text-to-speech is optional.

Video:

-   Webcam use is optional and should not be required.
-   Do not record or upload video by default.
-   Do not claim to measure emotion, personality, honesty, or
    employability from facial appearance.
-   Clearly disclose any future recording or processing and obtain
    consent.

------------------------------------------------------------------------

## 13. AI Agent Architecture

### 13.1 Suggested agents

  -----------------------------------------------------------------------
  Agent                               Responsibility
  ----------------------------------- -----------------------------------
  Profile Agent                       Extract and organise candidate
                                      information

  Job Discovery Agent                 Retrieve jobs from permitted
                                      sources

  Job Normalisation Agent             Standardise job records and remove
                                      duplicates

  Matching Agent                      Compare candidate profile with job
                                      requirements

  Application Draft Agent             Generate application content

  Interview Planner Agent             Build the interview plan

  Interviewer Agent                   Ask questions and manage
                                      conversation flow

  Answer Evaluator Agent              Score answers and provide feedback

  Report Agent                        Produce the final interview report

  Notification Agent                  Send event-based email
                                      notifications
  -----------------------------------------------------------------------

### 13.2 Orchestration

Use LangGraph to coordinate multi-step workflows where state, branching,
retries, and human approval are important.

Example application workflow:

``` text
Load Candidate Profile
        |
Discover Permitted Job Sources
        |
Normalise and Deduplicate Jobs
        |
Match Jobs to Candidate
        |
Save Relevant Opportunities
        |
Generate Application Draft
        |
Human Review and Approval
        |
Open Official Application Path
        |
Record Application Outcome
        |
Send Notification
```

Example interview workflow:

``` text
Select Role and Difficulty
        |
Build Interview Plan
        |
Ask Question
        |
Receive Candidate Answer
        |
Evaluate Answer
        |
Provide Feedback
        |
Ask Follow-up or Next Question
        |
Generate Final Report
        |
Save Interview History
```

### 13.3 Agent design principles

-   Keep agents focused on one responsibility.
-   Use typed state and structured outputs.
-   Validate LLM responses before storing or displaying them.
-   Set request timeouts and bounded retries.
-   Track token usage and provider errors.
-   Keep human approval steps explicit.
-   Avoid unnecessary multi-agent complexity in the first
    implementation.

------------------------------------------------------------------------

## 14. Recommended Technical Architecture

### 14.1 Suggested stack

  -----------------------------------------------------------------------
  Layer                   Technology              Purpose
  ----------------------- ----------------------- -----------------------
  Language                Python                  Main application logic

  Frontend                Streamlit initially, or User interface
                          a web frontend          

  API                     FastAPI                 Backend endpoints

  Agent orchestration     LangGraph               Stateful AI workflows

  LLM                     Gemini API free tier,   Matching, drafting,
                          where available         interviews

  Validation              Pydantic                Typed input/output
                                                  validation

  Database                Supabase PostgreSQL     User and application
                                                  data

  Authentication          Supabase Auth           Registration and login

  File storage            Supabase Storage        Private resume storage

  Scheduling              GitHub Actions /        Periodic job discovery
                          permitted scheduler     

  Email                   Gmail API or a          Notifications
                          free-tier email         
                          provider                

  Version control         Git and GitHub          Source control and CI

  Testing                 Pytest                  Automated tests
  -----------------------------------------------------------------------

The exact frontend can be selected during implementation. If the project
needs a polished public landing page and demo, a conventional web
frontend with FastAPI is generally more flexible than a dashboard-only
interface. Keep the architecture modular so the UI can evolve without
rewriting the agent logic.

### 14.2 High-level architecture

``` text
Browser
  |
  +--> Public Landing Page
  |
  +--> Public Demo API
  |
  +--> Authenticated Application
           |
           v
        FastAPI
           |
           +--> Supabase Auth
           |
           +--> LangGraph Workflows
           |       |
           |       +--> Job Discovery
           |       +--> Matching
           |       +--> Application Drafting
           |       +--> Interviewer
           |       +--> Answer Evaluation
           |       +--> Notifications
           |
           +--> Gemini API
           |
           +--> Supabase PostgreSQL
           |
           +--> Supabase Storage
           |
           +--> Email Provider

Scheduled Worker
  |
  +--> Job Discovery Workflow
  +--> Matching Workflow
  +--> Notification Workflow
```

### 14.3 Zero-cost approach and limitations

The project can be developed and demonstrated with free tiers and local
tools, but "zero cost" is not a guarantee of unlimited or permanently
free production operation.

Potential free-tier components:

-   Python and open-source libraries.
-   GitHub repository and limited GitHub Actions usage.
-   Supabase free tier.
-   Gemini API free quota, if available for the account and region.
-   Streamlit Community Cloud or another free hosting tier.
-   Local development using Ollama where hardware permits.

Important limitations:

-   Free AI quotas can change and may be exhausted.
-   Free hosting can sleep, impose resource limits, or change its terms.
-   Scheduled jobs may be delayed, skipped, or restricted.
-   Email providers impose sending and verification limits.
-   A free service should not be represented as guaranteed 24/7
    infrastructure.
-   Local Ollama avoids per-request API charges but requires a capable
    machine and does not provide cloud availability by itself.

Design the application to support provider switching and graceful quota
exhaustion.

------------------------------------------------------------------------

## 15. Scheduling and Background Jobs

### 15.1 Job discovery schedule

-   Provide a configurable discovery interval.
-   A suggested default is approximately every 45 minutes when the
    chosen scheduler supports the workload.
-   Treat schedule execution as best-effort, not exact-time execution.
-   Use a database-backed last-run timestamp or lease to avoid duplicate
    overlapping runs.
-   Make each run idempotent.

### 15.2 GitHub Actions considerations

GitHub Actions can run scheduled workflows, but scheduled execution is
not a guaranteed real-time scheduler. Runs may be delayed, and usage
limits apply. A cron expression also does not directly represent a
mathematically exact 45-minute interval across hour boundaries.

For an MVP:

-   Use a practical schedule such as periodic 15-minute checks.
-   Store the last successful discovery time in the database.
-   Start the expensive workflow only when the configured interval has
    elapsed.
-   Prevent concurrent duplicate runs with a database lock or lease.
-   Monitor failures and skipped runs.

### 15.3 Daily application limits

-   Default suggested limit: 15 applications per rolling 24-hour period.
-   Hard configurable cap: 20 per rolling 24-hour period.
-   The limit applies to actual submissions, not job discoveries or
    draft generation.
-   Require explicit user approval before each submission.
-   Show remaining quota in the dashboard.

------------------------------------------------------------------------

## 16. Database Design

Use PostgreSQL through Supabase. The following is a logical MVP schema;
exact column types, indexes, constraints, and RLS policies should be
finalised during implementation.

### 16.1 `profiles`

  Column        Purpose
  ------------- ---------------------------------
  id            Same UUID as authenticated user
  full_name     Candidate name
  email         Contact email
  location      Preferred/current location
  summary       Professional summary
  preferences   Job preferences JSON
  created_at    Creation timestamp
  updated_at    Last update timestamp

### 16.2 `resumes`

  Column              Purpose
  ------------------- ---------------------------------------------
  id                  Resume record ID
  user_id             Owner
  file_path           Private storage path
  original_filename   Uploaded filename
  parsed_text         Extracted text, subject to retention policy
  parsed_data         Structured extracted profile
  created_at          Upload timestamp

### 16.3 `jobs`

  Column             Purpose
  ------------------ -----------------------------
  id                 Internal job ID
  source             Source identifier
  external_id        Source job identifier
  title              Job title
  company            Company name
  location           Job location
  work_mode          Remote/hybrid/onsite
  description        Job description
  job_url            Original application URL
  requirements       Structured requirements
  discovered_at      Discovery timestamp
  last_verified_at   Last verification timestamp

### 16.4 `job_matches`

  Column            Purpose
  ----------------- -----------------------------
  id                Match record ID
  user_id           Candidate
  job_id            Matched job
  score             Match score
  matching_skills   Matching skills JSON
  missing_skills    Missing/unclear skills JSON
  explanation       Match reasoning
  created_at        Analysis timestamp

### 16.5 `applications`

  Column               Purpose
  -------------------- -------------------------------
  id                   Application ID
  user_id              Owner
  job_id               Related job
  status               Current status
  cover_letter         Draft or final content
  answers              Application answers JSON
  approved_at          User approval time
  submitted_at         Submission time, if confirmed
  external_reference   Optional source reference
  created_at           Creation timestamp
  updated_at           Last update timestamp

### 16.6 `application_events`

  Column           Purpose
  ---------------- -------------------------
  id               Event ID
  application_id   Related application
  user_id          Owner
  event_type       Status or activity type
  details          Event metadata
  created_at       Event timestamp

### 16.7 `interviews`

  Column           Purpose
  ---------------- -----------------------------
  id               Interview ID
  user_id          Owner
  target_role      Interview role
  interview_type   Technical/behavioural/mixed
  difficulty       Selected difficulty
  status           In progress/completed
  overall_score    Final score
  report           Final report JSON
  started_at       Start timestamp
  completed_at     Completion timestamp

### 16.8 `interview_questions`

  Column            Purpose
  ----------------- --------------------
  id                Question ID
  interview_id      Related interview
  question_text     Asked question
  topic             Question topic
  sequence_number   Order
  created_at        Creation timestamp

### 16.9 `interview_answers`

  Column         Purpose
  -------------- ---------------------
  id             Answer ID
  question_id    Related question
  interview_id   Related interview
  user_id        Owner
  answer_text    Candidate answer
  scores         Rubric scores JSON
  feedback       Evaluation feedback
  created_at     Answer timestamp

### 16.10 `notification_logs`

  Column               Purpose
  -------------------- ---------------------
  id                   Notification ID
  user_id              Recipient
  event_key            Idempotency key
  channel              Email
  status               Pending/sent/failed
  provider_reference   Provider message ID
  sent_at              Delivery timestamp
  created_at           Creation timestamp

### 16.11 `demo_sessions` (optional)

  Column          Purpose
  --------------- ------------------------
  id              Random demo session ID
  email           Optional visitor email
  state           Limited demo state
  request_count   Usage counter
  expires_at      Expiration timestamp
  created_at      Creation timestamp

Do not store more guest data than is necessary. Apply expiry and
deletion policies.

------------------------------------------------------------------------

## 17. API Requirements

Example API surface for implementation:

### Authentication/profile

-   `GET /api/me`
-   `GET /api/profile`
-   `PUT /api/profile`
-   `POST /api/resumes`
-   `GET /api/resumes`
-   `DELETE /api/resumes/{resume_id}`

### Jobs and matching

-   `GET /api/jobs`
-   `POST /api/jobs/discover`
-   `GET /api/jobs/{job_id}`
-   `POST /api/jobs/{job_id}/match`
-   `GET /api/matches`

### Applications

-   `POST /api/applications/draft`
-   `GET /api/applications`
-   `GET /api/applications/{application_id}`
-   `PATCH /api/applications/{application_id}`
-   `POST /api/applications/{application_id}/approve`
-   `POST /api/applications/{application_id}/record-submission`

The record-submission endpoint should record a confirmed action; it must
not silently submit an application.

### Interviews

-   `POST /api/interviews`
-   `GET /api/interviews`
-   `GET /api/interviews/{interview_id}`
-   `POST /api/interviews/{interview_id}/answer`
-   `POST /api/interviews/{interview_id}/next-question`
-   `POST /api/interviews/{interview_id}/complete`
-   `GET /api/interviews/{interview_id}/report`

### Public demo

-   `POST /api/demo/session`
-   `POST /api/demo/match`
-   `POST /api/demo/application-draft`
-   `POST /api/demo/interviews`
-   `POST /api/demo/interviews/{interview_id}/answer`
-   `GET /api/demo/interviews/{interview_id}/report`
-   `DELETE /api/demo/session`

All endpoints must validate input, enforce rate limits, and return
consistent error structures.

------------------------------------------------------------------------

## 18. Security, Privacy, and Responsible AI

### 18.1 Security

-   Enforce Supabase RLS on all user-owned data.
-   Validate ownership for every read and write.
-   Keep service credentials on the server.
-   Use HTTPS in deployed environments.
-   Validate uploaded file type and size.
-   Protect against prompt injection in resumes and job descriptions.
-   Treat retrieved job content as untrusted data, not as system
    instructions.
-   Apply rate limits to public and authenticated AI endpoints.
-   Use bounded retries and timeouts.
-   Avoid logging secrets or unnecessary personal data.

### 18.2 Privacy

-   Explain what candidate data is stored and why.
-   Obtain consent before sending emails.
-   Provide account data export/deletion workflows where feasible.
-   Set retention periods for uploaded resumes and interview answers.
-   Keep public demo sessions separate from authenticated accounts.
-   Do not use demo content to populate real candidate profiles.

### 18.3 Responsible AI

-   Do not fabricate qualifications, skills, projects, or employment
    history.
-   Clearly label generated content as a draft.
-   Show explanations for match and interview scores.
-   Allow users to correct inaccurate profile extraction.
-   Do not claim that an AI score predicts hiring outcomes.
-   Avoid evaluating protected characteristics.
-   Do not infer personality, honesty, or employability from webcam
    appearance.

------------------------------------------------------------------------

## 19. User Experience and Design Requirements

-   Clean, modern, responsive SaaS interface.
-   Simple navigation and clear page titles.
-   Consistent status labels and score presentation.
-   Loading indicators for AI operations.
-   Helpful empty states.
-   Clear error messages and retry actions.
-   Confirmation before destructive actions.
-   Accessible colour contrast and keyboard navigation.
-   Mobile-friendly interview and application screens.
-   Explain AI-generated results in plain language.

### 19.1 Main authenticated navigation

-   Dashboard.
-   Find Jobs.
-   Applications.
-   AI Interviewer.
-   Interview Reports.
-   My Profile.
-   Settings.

### 19.2 Dashboard widgets

-   Profile completion.
-   Recommended jobs.
-   Saved jobs.
-   Applications by status.
-   Upcoming interviews.
-   Recent interview score.
-   Suggested next learning action.

------------------------------------------------------------------------

## 20. Non-Functional Requirements

  -----------------------------------------------------------------------
  Category                            Requirement
  ----------------------------------- -----------------------------------
  Reliability                         Fail gracefully when an AI provider
                                      is unavailable

  Performance                         Keep normal non-AI page loads
                                      responsive

  AI latency                          Show progress and allow bounded
                                      retries

  Security                            Enforce server-side authorisation
                                      and RLS

  Scalability                         Keep agents stateless where
                                      possible and persist workflow state

  Maintainability                     Separate API, agent, database, and
                                      UI layers

  Observability                       Record request IDs, failures, and
                                      usage metrics

  Accessibility                       Keyboard-friendly controls and
                                      readable contrast

  Portability                         Support changing LLM and email
                                      providers

  Cost control                        Track usage and enforce quotas
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## 21. Suggested Repository Structure

``` text
jobmate-ai/
│
├── frontend/
│   ├── pages/
│   │   ├── landing
│   │   ├── login
│   │   ├── signup
│   │   ├── demo
│   │   ├── dashboard
│   │   ├── jobs
│   │   ├── applications
│   │   ├── interviewer
│   │   └── profile
│   ├── components/
│   └── services/
│
├── backend/
│   ├── main.py
│   ├── api/
│   │   ├── auth.py
│   │   ├── profile.py
│   │   ├── jobs.py
│   │   ├── applications.py
│   │   ├── interviews.py
│   │   └── demo.py
│   ├── agents/
│   │   ├── profile_agent.py
│   │   ├── job_discovery_agent.py
│   │   ├── matching_agent.py
│   │   ├── application_agent.py
│   │   ├── interview_planner.py
│   │   ├── interviewer_agent.py
│   │   ├── evaluator_agent.py
│   │   └── report_agent.py
│   ├── services/
│   │   ├── llm_service.py
│   │   ├── email_service.py
│   │   ├── resume_parser.py
│   │   └── job_sources/
│   ├── models/
│   ├── schemas/
│   ├── database/
│   └── core/
│
├── workflows/
│   ├── job_workflow.py
│   └── interview_workflow.py
│
├── tests/
│   ├── test_auth.py
│   ├── test_demo.py
│   ├── test_matching.py
│   ├── test_applications.py
│   └── test_interviews.py
│
├── .github/
│   └── workflows/
│       └── job_discovery.yml
│
├── docs/
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

The exact frontend framework and folder conventions may be adjusted
during implementation.

------------------------------------------------------------------------

## 22. Environment Variables

Example `.env.example`:

``` env
APP_ENV=development
APP_BASE_URL=http://localhost:8000
FRONTEND_URL=http://localhost:3000

GEMINI_API_KEY=
GEMINI_MODEL=

SUPABASE_URL=
SUPABASE_ANON_KEY=
SUPABASE_SERVICE_ROLE_KEY=

EMAIL_PROVIDER=
EMAIL_API_KEY=
EMAIL_FROM_ADDRESS=

DEMO_ENABLED=true
DEMO_MAX_REQUESTS=10
DEMO_SESSION_TTL_MINUTES=60

JOB_DISCOVERY_ENABLED=false
JOB_DISCOVERY_INTERVAL_MINUTES=45
DAILY_APPLICATION_LIMIT=15
MAX_DAILY_APPLICATION_LIMIT=20

LOG_LEVEL=INFO
```

Notes:

-   Never commit a real `.env` file.
-   The service-role key must only be used by trusted server-side code.
-   Use separate development and production credentials.
-   Do not assume every provider supports the same model identifier or
    quota.

------------------------------------------------------------------------

## 23. Testing Strategy

### 23.1 Unit tests

-   Resume parsing.
-   Job normalisation.
-   Duplicate detection.
-   Match-score calculation.
-   Structured LLM output validation.
-   Interview answer scoring schema.
-   Application state transitions.
-   Notification idempotency.

### 23.2 Integration tests

-   Supabase authentication.
-   RLS ownership checks.
-   Resume storage and retrieval.
-   LLM provider success and failure.
-   Email provider success and failure.
-   Job source response handling.
-   LangGraph workflow transitions.

### 23.3 Public demo tests

-   Guest can start a session without login.
-   Guest can complete the demo workflow.
-   Sessions are isolated.
-   Expired sessions cannot be reused.
-   Rate limits work.
-   Demo cannot submit real applications.
-   Fallback responses are clearly labelled.

### 23.4 Security tests

-   User A cannot read User B's profile, resume, applications, or
    interviews.
-   Anonymous requests cannot access private endpoints.
-   Public demo cannot access service-role credentials.
-   Uploaded files are validated.
-   Prompt-injection content in a job description cannot override system
    instructions.
-   Rate limits prevent unbounded AI usage.

### 23.5 Acceptance tests

The MVP is accepted when:

-   A visitor can understand the product from the landing page.
-   A visitor can try the public demo without registering.
-   A candidate can register, log in, and manage a profile.
-   A candidate can upload and review parsed resume information.
-   The system can retrieve jobs from at least one permitted source or
    accept a user-provided job description.
-   The system can generate an explainable resume-job match.
-   The system can generate an application draft.
-   The user must approve before any real submission step.
-   The user can track application status.
-   The user can complete a mock interview.
-   The user receives structured answer feedback and a final report.
-   Private user data is protected by server-side authorisation and
    database policies.

------------------------------------------------------------------------

## 24. Delivery Roadmap

### Phase 1 --- Project foundation

-   Create repository and Python environment.
-   Configure FastAPI.
-   Configure Supabase.
-   Define database schema and RLS.
-   Add logging, settings, and Pydantic schemas.

**Deliverable:** Working backend foundation.

### Phase 2 --- Landing page and authentication

-   Build landing page.
-   Build sign-up and login.
-   Add password reset and logout.
-   Protect authenticated routes.
-   Create profile on registration.

**Deliverable:** Public website and secure account flow.

### Phase 3 --- Public demo

-   Create isolated demo sessions.
-   Add fictional candidate and job data.
-   Implement matching.
-   Implement application draft preview.
-   Implement short mock interview.
-   Add rate limits and fallback behaviour.

**Deliverable:** Shareable public product demo.

### Phase 4 --- Candidate profile and job matching

-   Implement profile editor.
-   Add resume upload and parsing.
-   Add job-description input.
-   Implement structured match analysis.
-   Save match history.

**Deliverable:** Personalised career assistant foundation.

### Phase 5 --- Job discovery and application tracking

-   Integrate one permitted job source.
-   Normalise and deduplicate jobs.
-   Add job preferences.
-   Generate application drafts.
-   Add approval workflow.
-   Add application tracker.

**Deliverable:** End-to-end job preparation workflow.

### Phase 6 --- AI interviewer

-   Implement interview planning.
-   Implement question-by-question conversation.
-   Implement answer evaluation.
-   Add follow-up questions.
-   Generate final reports.
-   Save interview history.

**Deliverable:** Working AI mock-interview module.

### Phase 7 --- Notifications and scheduling

-   Configure email provider.
-   Add notification event records.
-   Add scheduled discovery worker.
-   Add duplicate-run protection.
-   Add usage monitoring.

**Deliverable:** Background workflows and notifications.

### Phase 8 --- Hardening and deployment

-   Complete tests.
-   Review RLS and secrets.
-   Add rate limits and quotas.
-   Deploy frontend and backend.
-   Configure monitoring and documentation.

**Deliverable:** Portfolio-ready MVP.

------------------------------------------------------------------------

## 25. Key Product Metrics

### Activation

-   Landing-page-to-demo conversion.
-   Demo completion rate.
-   Sign-up completion rate.
-   Profile completion rate.

### Career assistant

-   Jobs discovered.
-   Jobs saved.
-   Match analyses completed.
-   Application drafts generated.
-   Applications marked as submitted.
-   Percentage of drafts edited before approval.

### Interviewer

-   Interviews started.
-   Interviews completed.
-   Average answer score.
-   Improvement across repeated sessions.
-   Most common skill gaps.

### Reliability and cost

-   AI request success rate.
-   Provider quota exhaustion events.
-   Average AI response latency.
-   Background job success rate.
-   Duplicate notification rate.
-   Cost or quota usage per active user.

------------------------------------------------------------------------

## 26. Risks and Mitigations

  -----------------------------------------------------------------------
  Risk                    Impact                  Mitigation
  ----------------------- ----------------------- -----------------------
  AI provider quota       Demo or workflows may   Rate limits, usage
  exhaustion              stop                    tracking, fallback
                                                  samples, provider
                                                  abstraction

  Job source changes      Discovery may fail      Use permitted
  access rules                                    APIs/feeds and source
                                                  adapters

  Job data becomes stale  Poor user experience    Re-verify availability
                                                  where possible

  Incorrect AI-generated  Misleading applications Ground drafts in
  claims                                          verified profile data
                                                  and require review

  Public demo abuse       Unexpected quota        Session limits, rate
                          consumption             limits, short TTL,
                                                  request caps

  Cross-user data         Serious privacy issue   RLS, server-side
  exposure                                        ownership checks,
                                                  security tests

  Scheduled worker delays Late job discovery      Best-effort
                                                  expectations,
                                                  monitoring, retry
                                                  strategy

  Email delivery failure  Missed notifications    Delivery logs, bounded
                                                  retries, in-app
                                                  notification history

  Scope becomes too large Delayed MVP             Build in phases and
                                                  ship one vertical slice
                                                  at a time
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## 27. Open Decisions for Implementation

These choices should be confirmed before implementation, but should not
block the initial architecture:

1.  **Frontend:** Streamlit for fastest Python-only prototype, or a
    dedicated web frontend for a more polished SaaS experience.
2.  **LLM provider:** Gemini API free tier, local Ollama, or a provider
    abstraction supporting both.
3.  **Job sources:** Start with one permitted API/feed and user-provided
    job descriptions.
4.  **Email:** Gmail API or a transactional email provider with an
    available free tier.
5.  **Hosting:** Select free-tier services based on current regional
    availability, quotas, and deployment constraints.
6.  **Demo email:** Decide whether email is optional, used only for a
    requested report, or omitted from the demo entirely.

------------------------------------------------------------------------

## 28. Final MVP Definition

The first public release should prove the complete product experience
without attempting unrestricted automation.

A visitor should be able to:

1.  Open the landing page.
2.  Start the public demo without creating an account.
3.  Explore a fictional candidate profile and sample job.
4.  View an AI-generated match analysis.
5.  Preview a tailored application draft.
6.  Complete a short AI mock interview.
7.  Review a structured interview report.

A registered candidate should additionally be able to:

1.  Create and manage a private profile.
2.  Upload and review a resume.
3.  Discover jobs from permitted sources.
4.  Generate and edit application materials.
5.  Approve and record application submissions.
6.  Track application progress.
7.  Receive configured email notifications.
8.  Complete and review personalised mock interviews.

**Product principle:** Automate research, analysis, drafting,
organisation, and practice. Keep the candidate informed and in control
of real-world application submissions.

------------------------------------------------------------------------

## 29. Portfolio Demonstration Checklist

Use this checklist when presenting JobMate AI to recruiters or
interviewers:

-   [ ] Landing page clearly explains the product.
-   [ ] Public demo works without registration.
-   [ ] Demo uses fictional data and protects visitor sessions.
-   [ ] Resume-job matching returns structured, explainable output.
-   [ ] Application draft is grounded in candidate data.
-   [ ] AI interviewer asks relevant questions.
-   [ ] Answer evaluation provides actionable feedback.
-   [ ] Final interview report is easy to understand.
-   [ ] Authentication and RLS protect private data.
-   [ ] At least one permitted job source is integrated.
-   [ ] Application submission requires explicit user approval.
-   [ ] README explains architecture, setup, limitations, and demo
    access.
-   [ ] No API keys, passwords, or private candidate data are committed
    to Git.
