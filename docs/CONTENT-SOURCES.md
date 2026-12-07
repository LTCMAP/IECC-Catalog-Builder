# Where catalog text comes from

Every piece of the catalog that isn't course data has a row in `content/sources/source-map.csv`. The rows came from
Lori Barger's comments on the 2027–2028 draft catalog (December 2026): for each heading, she noted whether the text
lives on a page of iecc.edu (a Drupal node), in FileMaker, in a Board policy, or only in the catalog.

| Source | Rows | What the builder does |
|---|---|---|
| Website (Drupal node) | 76 | Reads that part of the page on every build and flags changes |
| Board policy + website | 5 | Same check on the web page; the policy text itself comes from `content/policies/` |
| Board policy | 4 | Text comes from `content/policies/` (`{{policy 500.36}}`) |
| FileMaker | 9 | Comes from the FileMaker export (program overviews and curricula) |
| Written for the catalog | 61 | Lives only in `content/sections/`; edit it there |
| Note | 6 | Notes about links on the website that can't print |

## How the website check works

1. Each build reads every page with **check = yes** (about 60 pages; same as the trustee check, so it needs iecc.edu).
2. It takes just the part of the page the catalog uses (the **part** column) and compares it with the copy saved in
   `content/sources/web/<id>.md` at the last review.
3. If the website text has changed, the build report shows **Website text changed** for that heading, with a link to the
   page. Someone updates the catalog text (or decides not to), then saves the new copies:

   ```
   catalog-builder.exe --update-web-sources
   ```

4. The report's **Where catalog text comes from** table lists every row, where it comes from, whether the website
   changed, and how much of the catalog's wording matches the live page today.

The first run after installing this has nothing to compare against: run once with `--update-web-sources` to save the
starting copies. `--no-web-checks` skips this check (and the trustee check) for offline runs.

### Using website text directly

A section file can print a saved copy as-is with a line containing only `{{web <id>}}`, for example
`{{web course-repeat-policy-500-4}}`. The text comes from the reviewed copy, not the live page, so nothing reaches the
catalog until someone has run `--update-web-sources`. Good candidates are the rows marked **same** in `matches_web`.

## The columns

| Column | Meaning |
|---|---|
| id | Short name, used for the saved copy and `{{web …}}` |
| section | Catalog section (matches `content/catalog.json`) |
| heading | The catalog heading the row is about |
| source | web, policy+web, policy, filemaker, written, note |
| policy | Board policy number, if any |
| node / url | The Drupal node (`https://iecc.edu/node/<node>`), or a full page address for program pages |
| part | Which part of the page (below) |
| check | yes = read and compare on every build |
| matches_web | Lori's note: same, partly (differs somewhere), or blank |
| notes | Lori's comment, word for word |

### Parts

| Part | Takes |
|---|---|
| `all` | The page's main content |
| `body:1`, `body:2,3`, `body:last` | Numbered body sections, in page order |
| `accordion:3`, `accordion:1-2` | Numbered accordion items, counted across the page |
| `accordion:Academic Calendar {year}` | The accordion with that title (`{year}` = the catalog year) |
| `heading:Transfer Students` | That heading and what follows, up to the next heading of its level |
| `paragraphs:1-2`, `paragraphs:2..-2` | Then only those paragraphs (negative counts from the end) |
| `until:7/1/2022` | Then stop at the first paragraph containing that text |

Combine with `;`, e.g. `all; until:7/1/2022`. If the website team rearranges a page, the report says **Not found on
page**; fix the part in the CSV.

## Also changed with this map

- The trustee check now reads **Node 2770** (`trustees_url` in `content/catalog.json`).
- The academic calendar is checked against **Node 1137**, using the accordion for the catalog's year.
- Program and policy links in the catalog are still the text in the content files; this map doesn't change them.

## The map, by section


### mission-vision-values

| Catalog text | Source | Node / page | Part | Notes |
|---|---|---|---|---|
| Mission · Vision · Values | Website | [236](https://iecc.edu/node/236) | accordion:1-2 | This page is Node 236 - Accordions 1 and 2 |

### student-learning

| Catalog text | Source | Node / page | Part | Notes |
|---|---|---|---|---|
| Student Learning | Website | [236](https://iecc.edu/node/236) | accordion:3 | This is Node 236 Accordion 3 |

### academic-calendar

| Catalog text | Source | Node / page | Part | Notes |
|---|---|---|---|---|
| Academic Calendar 2027-2028 | Website | [1137](https://iecc.edu/node/1137) | accordion:Academic Calendar {year} | Calendar will always be found on Node 1137 |

### board

| Catalog text | Source | Node / page | Part | Notes |
|---|---|---|---|---|
| Board of Trustees | Website | [2770](https://iecc.edu/node/2770) | all | Node 2770 Will need to figure out how to do the years. |

### administration

| Catalog text | Source | Node / page | Part | Notes |
|---|---|---|---|---|
| Administration | Website | [237](https://iecc.edu/node/237) | all | Node 237 - but website has “About” rather than Message. |
| Administration: academic and college leaders | Website | [798](https://iecc.edu/node/798) | all | Node 798 |
| Strategic Engagement Plan/Council | Written for the catalog |  |  | Written content - not web |
| Administration: district officers | Website | [798](https://iecc.edu/node/798) | all | Node 798 |

### general-information

| Catalog text | Source | Node / page | Part | Notes |
|---|---|---|---|---|
| General Information | Written for the catalog | [236](https://iecc.edu/node/236) |  | Some of this page is from Node 236, but could likely all just be written content, little changes over the years. |
| Accreditation | Website | [803](https://iecc.edu/node/803) | all | Node 803 (Somewhat) |
| Nondiscrimination Statement | Written for the catalog |  |  | Written content; will require a change if statement (italics) changes. Hasn’t changed in quite a while. |
| Consumer Information (500.33) | Written for the catalog | Policy 500.33 |  | Written content - webpage differs differs |
| Freedom of Information Act (100.37) | Written for the catalog | Policy 100.37 |  | Written Content - webpage differs |
| Purpose of Catalog | Written for the catalog |  |  | Written content |

### admission

| Catalog text | Source | Node / page | Part | Notes |
|---|---|---|---|---|
| Open Admission Policy (500.32) | Website | [17](https://iecc.edu/node/17) · Policy 500.32 | all; paragraphs:2..-2 | Node 17 with the exception of the first paragraph on the webpage and the last (which is the nondiscrimination statement) |
| Catalog Term Policy (500.36) | Website | [1757](https://iecc.edu/node/1757) · Policy 500.36 | all | Node 1757 (except for last sentence on the webpage) |
| Readmission | Website | [866](https://iecc.edu/node/866) | all | Node 866 - All good except for the web links to the policy that the catalog identifies as App. A |
| Residency Policy (500.15) | Website | [966](https://iecc.edu/node/966) · Policy 500.15 | all | Node 966 - entire webpage agrees with this. |
| First-Year Housing Policy (500.40) | Website | [2750](https://iecc.edu/node/2750) · Policy 500.40 | all; paragraphs:1-2 | This is the first 2 paragraphs of Node 2750 |
| Required High School Subject Patterns | Website | [871](https://iecc.edu/node/871) | all | Node 871 - entire webpage is good/agrees. |
| Credit for Prior Learning (500.5) | Website | [893](https://iecc.edu/node/893) · Policy 500.5 | all; until:7/1/2022 | Node 893, but only up to the 7/1/2022 note on the web. |
| Credit for Prior Learning: procedures sentence | Written for the catalog |  |  | Written content. |
| Transfer Credit Policy (500.9) | Website | [885](https://iecc.edu/node/885) · Policy 500.9 | all | Node 885 with the exception of the Reverse Transfer topic, which differs on the website. |
| Student Placement Policy (500.13) | Website | [865](https://iecc.edu/node/865) · Policy 500.13 | body:1 | Node 865 (Body Section 1 ONLY) |
| Developmental Education | Website | [865](https://iecc.edu/node/865) | body:last | Node 865 - Final Body Section only. |
| International Students | Website | [1140](https://iecc.edu/node/1140) | body:1 | Node 1140 - Body Section 1 only. |
| English as a Second Language | Website | [1146](https://iecc.edu/node/1146) | all | Node 1146 |
| English as a Second Language: ESL testing sentence | Written for the catalog |  |  | Written content |
| International Students: Health Insurance | Website | [1140](https://iecc.edu/node/1140) | body:last | Node 1140 - Final Body Section only |
| Student Enrollment and Registration Checklist | Written for the catalog | [2668](https://iecc.edu/node/2668) |  | Written content and it is also used as a pdf on Node 2668. Could alternately add it to the webpage in some manner and then pull it in from there. |

### academic-information

| Catalog text | Source | Node / page | Part | Notes |
|---|---|---|---|---|
| Credit | Website | [112](https://iecc.edu/node/112) | body:1 | Node 112 - Body Section 1 (General Information) |
| Dual Credit | Written for the catalog |  |  | Written Content |
| Grades and Grading System (500.35) | Website | [903](https://iecc.edu/node/903) · Policy 500.35 | all | Node 903 - all good except for Pass/Fail Grades and Final Grades which differ due to links on web. |
| Course Repeat Policy (500.4) | Website | [899](https://iecc.edu/node/899) · Policy 500.4 | all | Node 899 - catalog and web agree |
| Withdrawal Policy (500.30) | Website | [912](https://iecc.edu/node/912) · Policy 500.30 | all | Node 912 - Good except as noted for Student-initiate Action... |
| Withdrawal Policy: official action sentence | Note |  |  | Website has an additional paragraph (after this paragraph) with a link. |
| Distance Education | Website | [76](https://iecc.edu/node/76) | all | Node 76 |
| Distance Education: Getting Started tutorial | Website | [919](https://iecc.edu/node/919) | all | Node 919 but differs - might be able to duplicate; otherwise Written Content. |
| Distance Education: availability sentence | Written for the catalog |  |  | Written Content |
| Online Courses | Website | [76](https://iecc.edu/node/76) | all | Node 76 |
| Advisement | Website | [59](https://iecc.edu/node/59) | body:1 | Node 59 - First Body Section (first column) |
| Advisement: degree evaluation link | Note |  |  | This is a link on the web and can’t be in the catalog. |
| Financial Aid Satisfactory Academic Progress link | Note |  |  | This is a link on the web. Could be here too, but would need to be www.iecc.edu/satprog. |
| Student Attendance Policy (500.41) | Website | [1892](https://iecc.edu/node/1892) · Policy 500.41 | body:1 | Node 1892 - Body Section 1 only |
| Term Honors (500.46) | Website | [908](https://iecc.edu/node/908) · Policy 500.46 | all | Node 908 - web and catalog are the same |
| Graduation Requirements Policy (500.38) | Website | [905](https://iecc.edu/node/905) · Policy 500.38 | all | Node 905, but differences. |
| Transcript Requests | Website | [909](https://iecc.edu/node/909) | all | Node 909, but different. |
| CAREER Agreements | Website | [315](https://iecc.edu/node/315) | all | Node 315 - website and catalog the same |
| Articulation Agreements | Written for the catalog |  |  | Written Content |
| Franklin University Alliance | Written for the catalog |  |  | Written Content |
| Persistence and Degree Completion | Written for the catalog |  |  | Written Content - not on the web and not a policy. Always been a mystery. |
| Educational Guarantee Policies (800.10 & 800.11) | Website | [900](https://iecc.edu/node/900) · Policy 800.10 | body:1 | Node 900 - Body Section 1 |
| Educational Guarantee: Appendix E sentence | Written for the catalog |  |  | Written Content. |
| Academic Freedom Policy (800.6) | Website | [894](https://iecc.edu/node/894) · Policy 800.6 | all | Node 894 - web same as catalog |
| Academic Integrity Policy (500.25) | Website | [895](https://iecc.edu/node/895) · Policy 500.25 | all | Node 895 |
| Academic Integrity: disciplinary actions sentence | Website | [895](https://iecc.edu/node/895) | all | Node 895, but differs. |

### student-rights

| Catalog text | Source | Node / page | Part | Notes |
|---|---|---|---|---|
| Americans with Disabilities Act (100.12) | Written for the catalog | [1136](https://iecc.edu/node/1136) · Policy 100.12 |  | Written Content. Differs from Node 1136 |
| Nondiscrimination Policy (100.8) | Board policy | Policy 100.8 |  | This is policy content and not website. |
| Family Educational Rights and Privacy | Website | [872](https://iecc.edu/node/872) | all | Node 872, but more info on web., |
| FERPA: complete policy sentence | Written for the catalog |  |  | Written Content |
| Student Religious Observances Policy (500.34) | Written for the catalog | Policy 500.34 |  | Written content due to the paragraph that HAS to be in the catalog. |
| Appropriate Use of Information Technology Resources Policy (200.2) | Written for the catalog | Policy 200.2 |  | Written Content |
| Student Email and Electronic Communications | Website | [839](https://iecc.edu/node/839) | all | This is a paragraph from the policy - Node 839. |
| Campus Safety and Security | Written for the catalog |  |  | Written Content |
| Emergency Management (100.24) | Written for the catalog | Policy 100.24 |  | Written Content |
| IECC Alerts | Written for the catalog |  |  | Written Content |
| Weapons and Concealed Firearms Policy (100.28) | Website | [1086](https://iecc.edu/node/1086) · Policy 100.28 | body:1 | Node 1086 Body Section 1. |
| Weapons: Appendix H sentence | Written for the catalog |  |  | Written Content |
| Alcohol-free/Drug-free Campus Policy (100.9) | Written for the catalog | Policy 100.9 |  | Written Content |
| Tobacco-free/Smoke-free Campus Policy (100.15) | Written for the catalog | Policy 100.15 |  | Written Content |
| Preventing Sexual Misconduct (100.31) | Written for the catalog | Policy 100.31 |  | Written Content |
| Sex Offender Registration | Website | [1091](https://iecc.edu/node/1091) | all | Node 1091 - web and catalog match. |
| Chronic Communicable Diseases (100.10) | Website | [1097](https://iecc.edu/node/1097) · Policy 100.10 | all | Node 1097 - Same on web |
| Hazing Policy (500.28) | Website | [2567](https://iecc.edu/node/2567) · Policy 500.28 | all | Node 2567 - same on web, but there are some links that would need to be removed. |
| Hazing: transparency report sentence | Written for the catalog |  |  | Written Content |
| Student Conduct Policy (500.8) | Website | [1092](https://iecc.edu/node/1092) · Policy 500.8 | all | Node 1092 - same on web except for final paragraph. |
| Student Conduct: where to view the code | Note |  |  | Differs on web |
| Policy to Address a Complaint (100.16) | Website | [907](https://iecc.edu/node/907) · Policy 100.16 | all | Node 907 with differences noted below |
| Complaints: D. Students in Distance Delivery Education | Note |  |  | This topic differs on web - problematic links on web. |

### student-services

| Catalog text | Source | Node / page | Part | Notes |
|---|---|---|---|---|
| Benefits Navigator/HOUSE Liaison | Written for the catalog |  |  | Written Content |
| College and Career Center Specialists | Website | [1165](https://iecc.edu/node/1165) | all | Node 1165, but probably consider just using written content since there’s more on the webpage and the final sentence here will need to be written in. |
| Child Care | Written for the catalog |  |  | Written Content |
| MyIECC | Website | [840](https://iecc.edu/node/840) | all | Node 840 - matches web |
| Learning Commons | Written for the catalog |  |  | Written Content |
| Counseling and Mental Health Resources | Written for the catalog |  |  | Written Content |
| Veterans’ Services | Written for the catalog |  |  | Written Content |
| Dining Dollars Meal Plans: intro | Website | [1238](https://iecc.edu/node/1238) | all | Similar on Node 1238, but we didn’t single out OCC here to keep it more general. |
| Dining Dollars Meal Plans | Website | [1238](https://iecc.edu/node/1238) | all | Node 1238 |
| Federal TRIO Programs | Written for the catalog |  |  | Written Content - Content is reviewed by Wain and Tiffany each year |
| Adult Education | Written for the catalog |  |  | Written Content |
| Perkins V | Written for the catalog |  |  | Written Content (Rob Jackman) |
| Student Organizations and Athletics | Written for the catalog |  |  | Written Content |
| Business and Industry | Written for the catalog |  |  | Written Content |

### financial

| Catalog text | Source | Node / page | Part | Notes |
|---|---|---|---|---|
| Tuition | Written for the catalog |  |  | Written Content - There are many times that there are 2 sets of Tuition included on web due to the current term’s tuition being in effect when updated tuition needs to be posted for an upcoming term. |
| Universal Fees | Website | [143](https://iecc.edu/node/143) | accordion:1 | Node 143 - First Accordion |
| Miscellaneous Fees | Website | [143](https://iecc.edu/node/143) | accordion:2 | Node 143 - Second accordion |
| Program & Course Fees | Website | [143](https://iecc.edu/node/143) | accordion:3 | Node 143 - Third accordion |
| Program & Course Fees: footnotes | Website | [143](https://iecc.edu/node/143) | accordion:3 | These are within Node 143 as well |
| Tuition Waivers | Written for the catalog | [138](https://iecc.edu/node/138) |  | Written Content - Ref Node 138 |
| Refund Policy | Website | [970](https://iecc.edu/node/970) | all | Node 970, but there are a couple of sentences on the website with links and those are not identified here. |
| Student Financial Aid | Written for the catalog |  |  | Written Content - lots of this is duplicated on the web and in the handbook, but it does not present the same. |

### transfer

| Catalog text | Source | Node / page | Part | Notes |
|---|---|---|---|---|
| Transfer Program Information | Website | [1784](https://iecc.edu/node/1784) | all | I’m assuming this will be replaced by something else. This table is on Node 1784 |
| Transfer Programs | Written for the catalog |  |  | Written Content that could change. |
| IAI General Education Core Curriculum | Website | [1717](https://iecc.edu/node/1717) | body:1 | Node 1717 - Body Section 1 |
| General Education Core Curriculum Credential – C104 | Website | [1717](https://iecc.edu/node/1717) | body:2 | Node 1717 - Body Section 2 |
| IAI GECC: link to course list | Note |  |  | This is a link on the website to a pdf of the next page. |
| IAI GECC Codes | Written for the catalog |  |  | This is not on the website and I don’t know why we have to have it. The next page identifies all of these. |
| IAI GECC Courses | Written for the catalog | [1717](https://iecc.edu/node/1717) |  | This is written content and I use this page as a pdf link on Node 1717. Eventually you MIGHT be able to pull this in from FMPro if we’re able to identify the Gen Eds in the Column we’ve discussed. |
| Associate in Science (AS D110) and the two outlines after it | Written for the catalog |  |  | This and the following 2 pages are written content….and a joy to maintain. (NOT) They are not on the website in this form. With the intro of the other 29 Transfer Outlines, I don’t know what the future of these 3 are. |
| Associate in General Studies (AGS D595) | Written for the catalog |  |  | Written Content - not on web in this format. |
| Certificate in General Studies (GENST C596) | Written for the catalog |  |  | Written Content - not on web in this format. |

### health

| Catalog text | Source | Node / page | Part | Notes |
|---|---|---|---|---|
| Nursing: introduction | Written for the catalog |  |  | Written content - there is similar content on the web, but not the exact same. |
| Nursing: Application Deadline and Requirements | Website | [1068](https://iecc.edu/node/1068) | all | Node 1068, but there’s info that precedes it on the webpage. |
| Nursing: second-year applicants | Written for the catalog |  |  | I think this is all written content - may be in the handbook too. Although some may be duplicated in FMPro Program Overview. |
| Nursing: Program Costs | Written for the catalog |  |  | Written Content |
| Associate Degree in Nursing (NUR D350) | FileMaker |  |  | Will come from FMPro I assume. This might get tricky depending on whether the Program Overview will be used from FMPro. |
| Academic Progress/Nursing | FileMaker |  |  | Some of this is in FMPro Program Overview. |
| Basic Nurse Assistant Training Program | FileMaker |  |  | This is all from FMPro - the Program Overview and the curricula (which is good I would think) |
| Health Careers Certificate (HLTH C196) | FileMaker |  |  | This is all from FMPro - the Program Overview and the curricula (which is good I would think) |
| Physical Therapist Assistant (PTA D346) | Written for the catalog |  |  | Written Content |
| PTA: Accreditation and Licensing | Website | [1901](https://iecc.edu/node/1901) | all | Node 1901 |
| PTA: licensure statement | FileMaker |  |  | This statement is from FMPro |
| PTA: Application Requirements | Website | [1901](https://iecc.edu/wvc/pta?page_num=1&college=iecc) | heading:Application Requirements | Node 1901 - https://iecc.edu/wvc/pta?page_num=1&college=iecc NOTE: If the pages’ sequence changes then so does this url. |
| PTA: Requirements after acceptance | Website | [1901](https://iecc.edu/wvc/pta?page_num=2&college=iecc) | heading:Requirements after the Student is Accepted | Node 1901 - https://iecc.edu/wvc/pta?page_num=2&college=iecc NOTE: If the pages’ sequence changes then so does this url. |
| PTA: Program Costs | Written for the catalog |  |  | Written Content |
| PTA: Program Progression | FileMaker |  |  | All of this is from FMPRo. |
| Radiography (XRAY D327) | Website | [1259](https://iecc.edu/node/1259) | all | Node 1259 - I’m sure a lot of this is on the website, but it’s not in this same format/same pages, etc. |
| Radiography: Application Requirements | Website | [page](https://iecc.edu/radtech?page_num=1&college=iecc) | heading:Application Requirements | From this page: https://iecc.edu/radtech?page_num=1&college=iecc |
| Radiography: Prospective Students | Written for the catalog |  |  | Dept head probably needs to reconcile all of this info. |
| Radiography: Required Technical Standards | Website | [page](https://iecc.edu/radtech?page_num=1&college=iecc) | all | On this page https://iecc.edu/radtech?page_num=1&college=iecc |
| Radiography: Accepted Students | Website | [page](https://iecc.edu/radtech?page_num=2&college=iecc) | heading:Accepted Students | This is on this page: https://iecc.edu/radtech?page_num=2&college=iecc |
| Radiography: Transfer Students | Website | [page](https://iecc.edu/radtech?page_num=1&college=iecc) | heading:Transfer Students | Probably need to have written content - it’s on this page https://iecc.edu/radtech?page_num=1&college=iecc but includes a link to the Transfer Credit Policy.: |
| Radiography: Conduct and Health | Website | [page](https://iecc.edu/radtech?page_num=1&college=iecc) | all | On this page: https://iecc.edu/radtech?page_num=1&college=iecc |
| Radiography: Program Costs | Written for the catalog |  |  | Written Content |
| Radiography curriculum (XRAY D327) | FileMaker |  |  | FMPro curricula |
| Medical Laboratory Technician (MLT D249) | FileMaker |  |  | From FMPro Program Overview |
| MLT: how to apply | Written for the catalog |  |  | Written Content |
| MLT: Accreditation | Website | [1012](https://iecc.edu/node/1012) | heading:Accreditation | From Node 1012 |
| MLT: Program Costs | Written for the catalog |  |  | Written Content |
| MLT: curriculum | FileMaker |  |  | FMPro Curricula |

### cte

| Catalog text | Source | Node / page | Part | Notes |
|---|---|---|---|---|
| Career and Technical Programs | Written for the catalog |  |  | I think all of this is written content - I didn’t find it on the web. |
| Career and Technical Programs: introduction | Written for the catalog |  |  | Written Content |

### courses

| Catalog text | Source | Node / page | Part | Notes |
|---|---|---|---|---|
| Course Numbering | Website | [109](https://iecc.edu/node/109) | all | Node 109 |
| Course Availability | Written for the catalog |  |  | Written Content |
| Course Prefixes | Written for the catalog | [109](https://iecc.edu/node/109) |  | Written Content - I also save this page as a pdf and post on Node 109 The only other place this info resides is in Banner. |

### appendices

| Catalog text | Source | Node / page | Part | Notes |
|---|---|---|---|---|
| Time to Completion for CTE Curricula Policy (800.5) | Board policy + website | [911](https://iecc.edu/node/911) · Policy 800.5 | all | Policy 800.5 and Node 911 |
| Dual Credit Policy (500.31) | Board policy | Policy 500.31 |  | Dual Credit Policy 500.31 - no Node that I’m aware of |
| Appendix: Credit for Prior Learning: Military Training/Experience | Website | [893](https://iecc.edu/node/893) | accordion:1 | Node 893 - first accordion |
| Appendix: Credit for Prior Learning: Certifications and Licensures | Website | [893](https://iecc.edu/node/893) | accordion:2 | Node 893 - second accordion |
| Appendix: Credit for Prior Learning: Tests/Examinations | Website | [893](https://iecc.edu/node/893) | accordion:3 | Node 893 - third accordion |
| Appendix: Credit for Prior Learning: State Seal of Biliteracy | Website | [893](https://iecc.edu/node/893) | accordion:4 | Node 893 - 4th accordion |
| Appendix: Credit for Prior Learning: Portfolio Evaluation | Website | [893](https://iecc.edu/node/893) | accordion:5 | Node 893 - 5th accordion. |
| Appendix: Persistence and Degree Completion | Written for the catalog |  |  | Written Content - appears nowhere but in the catalog |
| Appendix: Educational Guarantee Policies | Website | [900](https://iecc.edu/node/900) | body:2 | Node 900 - Body Section 2 |
| Appendix: Family Educational Rights and Privacy Policy (500.11) | Board policy | [872](https://iecc.edu/node/872) · Policy 500.11 |  | Policy 500.11 and it’s a pdf on Node 872 |
| Appendix: Appropriate Use of Information Technology Resources Policy (200.2) | Board policy + website | [839](https://iecc.edu/node/839) · Policy 200.2 | body:2 | Policy 200.2 and also Node 839 - Body Section 2 only |
| Appendix: Weapons and Concealed Firearms Policy (100.28) | Board policy + website | [1086](https://iecc.edu/node/1086) · Policy 100.28 | all | Policy 100.28 and Node 1086 |
| Appendix: Alcohol-free/Drug-free Campus Policy (100.9) | Board policy + website | [1101](https://iecc.edu/node/1101) · Policy 100.9 | body:1,3 | Policy 100.9 and Node 1101 - Body Sections 1 and 3 only |
| Appendix: Tobacco-free/Smoke-free Campus Policy (100.15) | Board policy + website | [1102](https://iecc.edu/node/1102) · Policy 100.15 | body:1,3 | Policy 100.15 and Node 1102 - Body Section 1 and 3 |
| Appendix: Preventing Sexual Misconduct Policy (100.31) | Board policy | Policy 100.31 |  | Policy 100.31 only |
| Illinois Eastern Community College District No. 529 | Written for the catalog |  |  | This is the only place this is found |
