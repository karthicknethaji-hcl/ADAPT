# Requirements coverage report (M9, generated)

Counts from the files: **191 requirements** and **49 stories** in 11 spec files; **255 test files** read. A requirement counts as covered when a test file names its ID. That shows a test is aimed at it, not that the test is enough. A short story ID (D4, H1) is matched as a whole word and can match by accident, and a range such as `DLV-05 to DLV-09` in a test file counts for every ID in it [P].

- Requirements named by at least one test file: **190 of 191**
- Requirements no test file names: **1**
- Stories named by at least one test file: **48 of 49**; none: **1**

## Requirements with no test naming them

DIS-36

## Stories with no test naming them

D7

## Why an ID has no test naming it (written by hand, checked against the files)

- **DIS-36**: Solution Options. The M6 approval moved this screen to Design as 'No, Suggest Options' (DSV-01 to DSV-04, story V1); `tests/backend/test_design_b.py` and the Design screen tests cover it under the DSV IDs. Spec 05 still carries the DIS-36 text: listed as drift.
- **D7**: Story D7 'Solution options' (DIS-36), moved to Design with the same M6 amendment; covered as story V1.

## Reconciliation with the register of spec 09 section 1

Spec 09 lists 178 requirements (20 Nov 2026). Counted from the spec files now: **191**. The specs grew after the register was written; the IDs numbered above the register's count for their spec are the ones added since.

| Spec file | Register | Counted now | Difference | IDs above the register |
|---|---|---|---|---|
| 01_Foundation_Spec.md | 25 | 25 | +0 | none |
| 02_AI_Service_Spec.md | 22 | 22 | +0 | none |
| 03_Home_Spec.md | 14 | 14 | +0 | none |
| 04_Frame_Spec.md | 21 | 23 | +2 | FRM-22, FRM-23 |
| 05_Discover_Spec.md | 37 | 44 | +7 | DIS-38, DIS-39, DIS-40, DIS-41, DIS-42, DIS-43, DIS-44 |
| 06_Design_and_Validate_Spec.md | 19 | 23 | +4 | DSV-20, DSV-21, DSV-22, DSV-23 |
| 07_Overview_Deliverables_Decide_Deliver_Spec.md | 24 | 24 | +0 | none |
| 08_User_Management_Skeleton_Spec.md | 6 | 6 | +0 | none |
| 10_Reference_Data_Spec.md | 10 | 10 | +0 | none |
| **All** | **178** | **191** | **+13** | |

Spec 07's count is OVW (6), DLV (9), DCD (5) and RDM (4). A requirement is added to a spec without the register being updated: the register is a snapshot, not a rule.


## Requirements, by spec

### 01_Foundation_Spec.md

| ID | Test files naming it | Example files |
|---|---|---|
| FND-01 | 5 | frontend/src/screens/Initiative/InitiativeRoutes.test.tsx; frontend/src/shell/AppShell.test.tsx |
| FND-02 | 4 | frontend/src/screens/Initiative/InitiativeRoutes.test.tsx; frontend/src/shell/AppShell.test.tsx |
| FND-03 | 7 | frontend/src/screens/Design/DesignPage.test.tsx; frontend/src/screens/Discover/DiscoverPage.test.tsx |
| FND-04 | 4 | frontend/src/screens/Frame/FramePage.test.tsx; frontend/src/shell/AppShell.test.tsx |
| FND-05 | 9 | frontend/src/screens/Discover/AnalysisRunning.test.tsx; frontend/src/screens/Discover/findings/FindingsTabs.test.tsx |
| FND-06 | 26 | frontend/src/api/initiatives.test.ts; frontend/src/screens/Design/DesignPage.test.tsx |
| FND-07 | 14 | frontend/src/screens/Deliverables/DeliverablesPage.test.tsx; frontend/src/screens/Design/DesignPage.test.tsx |
| FND-08 | 5 | frontend/src/screens/catalogue/CataloguePage.test.tsx; frontend/src/screens/deliverablesLanguage.test.ts |
| FND-09 | 8 | frontend/src/ui/EvidenceBlock/EvidenceBlock.test.tsx; tests/backend/test_discover_pipeline_full.py |
| FND-10 | 4 | frontend/src/ui/ReviewActions/ReviewActions.test.tsx; tests/backend/test_discover_pipeline_full.py |
| FND-11 | 19 | frontend/src/screens/Discover/NotSuppliedEdit.test.tsx; frontend/src/screens/Discover/StepDetails.test.tsx |
| FND-12 | 2 | frontend/src/ui/EvidenceBlock/EvidenceBlock.test.tsx; tests/backend/test_discover_step_details.py |
| FND-13 | 12 | frontend/src/App.test.tsx; frontend/src/screens/Design/DesignPage.test.tsx |
| FND-14 | 14 | tests/backend/test_data_dir_override.py; tests/backend/test_discover_api.py |
| FND-15 | 12 | tests/backend/test_discover_ingest.py; tests/backend/test_discover_pipeline_stores.py |
| FND-16 | 1 | frontend/scripts/style-check.test.mjs |
| FND-17 | 58 | frontend/scripts/m9-css.test.mjs; frontend/src/screens/Design/DesignPage.test.tsx |
| FND-18 | 2 | frontend/src/ui/Swimlane/geometryTokens.test.ts; frontend/src/ui/tokens/contrast.test.ts |
| FND-19 | 1 | frontend/scripts/style-check.test.mjs |
| FND-20 | 11 | frontend/scripts/structure.test.mjs; frontend/src/screens/catalogue/CataloguePage.test.tsx |
| FND-21 | 2 | frontend/src/screens/catalogue/CataloguePage.test.tsx; frontend/src/ui/RefineDock/RefineDock.test.tsx |
| FND-22 | 5 | frontend/src/screens/Discover/findings/FindingsTabs.test.tsx; frontend/src/screens/catalogue/CataloguePage.test.tsx |
| FND-23 | 8 | frontend/src/screens/catalogue/CataloguePage.test.tsx; frontend/src/ui/DetailList/DetailList.test.tsx |
| FND-24 | 3 | frontend/scripts/style-check.test.mjs; frontend/src/ui/layout/ScreenFrame.test.tsx |
| FND-25 | 2 | frontend/scripts/style-check.test.mjs; frontend/src/ui/Icon/Icon.test.tsx |

### 02_AI_Service_Spec.md

| ID | Test files naming it | Example files |
|---|---|---|
| AIS-01 | 4 | tests/backend/test_gateway.py; tests/backend/test_gateway_structured.py |
| AIS-02 | 2 | tests/backend/test_config.py; tests/backend/test_gateway.py |
| AIS-03 | 3 | tests/backend/test_config.py; tests/backend/test_gateway.py |
| AIS-04 | 3 | tests/backend/test_config.py; tests/backend/test_gateway.py |
| AIS-05 | 2 | tests/backend/test_prompt_loader.py; tests/backend/test_runs.py |
| AIS-06 | 5 | tests/backend/test_discover_pipeline_read.py; tests/backend/test_discover_pipeline_units.py |
| AIS-07 | 5 | tests/backend/test_gateway_structured.py; tests/backend/test_runs.py |
| AIS-08 | 12 | tests/backend/test_discover_ids.py; tests/backend/test_discover_pipeline_full.py |
| AIS-09 | 7 | tests/backend/test_discover_ids.py; tests/backend/test_runs.py |
| AIS-10 | 9 | tests/backend/test_discover_ids.py; tests/backend/test_discover_pipeline_units.py |
| AIS-11 | 14 | frontend/src/screens/Design/FitGapRefine.test.tsx; frontend/src/screens/Discover/AnalysisRunning.test.tsx |
| AIS-12 | 10 | frontend/src/screens/Discover/DiscoverPage.test.tsx; frontend/src/screens/Discover/discoverModel.test.ts |
| AIS-13 | 21 | frontend/src/screens/Design/FitGapRefine.test.tsx; frontend/src/screens/Discover/DiscoverPage.test.tsx |
| AIS-14 | 4 | frontend/src/ui/RunCard/RunCard.test.tsx; tests/backend/test_rehearsal_path_a.py |
| AIS-15 | 2 | tests/backend/test_discover_golden.py; tests/backend/test_discover_pages.py |
| AIS-16 | 4 | tests/backend/test_discover_pages.py; tests/backend/test_discover_pipeline_read.py |
| AIS-17 | 6 | frontend/src/api/discover.test.ts; frontend/src/screens/Discover/StepDetails.test.tsx |
| AIS-18 | 12 | frontend/src/screens/Design/FitGapRefine.test.tsx; frontend/src/screens/Discover/ProcessRefine.test.tsx |
| AIS-19 | 9 | frontend/src/screens/Design/FitGapRefine.test.tsx; frontend/src/screens/Discover/ProcessRefine.test.tsx |
| AIS-20 | 7 | tests/backend/test_call_log.py; tests/backend/test_gateway.py |
| AIS-21 | 3 | tests/backend/test_repository_runs.py; tests/backend/test_runs.py |
| AIS-22 | 3 | tests/backend/test_call_log.py; tests/backend/test_gateway.py |

### 03_Home_Spec.md

| ID | Test files naming it | Example files |
|---|---|---|
| HOM-01 | 2 | frontend/src/screens/Home/HomeScreen.test.tsx; frontend/src/ui/Banner/Banner.test.tsx |
| HOM-02 | 3 | frontend/src/screens/Home/HomeScreen.test.tsx; frontend/src/ui/Banner/Banner.test.tsx |
| HOM-03 | 6 | frontend/src/api/initiatives.test.ts; frontend/src/screens/Home/HomeScreen.test.tsx |
| HOM-04 | 5 | frontend/src/screens/Home/HomeScreen.test.tsx; frontend/src/screens/Home/homeModel.test.ts |
| HOM-05 | 4 | frontend/src/screens/Home/HomeScreen.test.tsx; frontend/src/screens/Home/homeModel.test.ts |
| HOM-06 | 7 | frontend/src/screens/Home/HomeScreen.test.tsx; frontend/src/ui/InitiativeCard/InitiativeCard.test.tsx |
| HOM-07 | 5 | frontend/src/screens/Home/HomeScreen.test.tsx; frontend/src/ui/Menu/Menu.test.tsx |
| HOM-08 | 3 | frontend/src/screens/Home/HomeScreen.test.tsx; tests/backend/test_initiatives_api.py |
| HOM-09 | 6 | frontend/src/screens/Home/HomeScreen.test.tsx; frontend/src/screens/Home/homeModel.test.ts |
| HOM-10 | 5 | frontend/src/api/initiatives.test.ts; frontend/src/screens/Home/HomeScreen.test.tsx |
| HOM-11 | 7 | frontend/src/api/initiatives.test.ts; frontend/src/screens/Home/HomeScreen.test.tsx |
| HOM-12 | 5 | frontend/src/api/initiatives.test.ts; frontend/src/screens/Home/HomeScreen.test.tsx |
| HOM-13 | 5 | frontend/src/screens/Home/HomeScreen.test.tsx; tests/backend/test_discover_approve_api.py |
| HOM-14 | 4 | frontend/src/screens/Home/HomeScreen.test.tsx; frontend/src/ui/Button/Button.test.tsx |

### 04_Frame_Spec.md

| ID | Test files naming it | Example files |
|---|---|---|
| FRM-01 | 5 | frontend/src/screens/Frame/DescribeForm.test.tsx; frontend/src/screens/Initiative/InitiativeRoutes.test.tsx |
| FRM-02 | 3 | frontend/src/screens/Frame/DescribeForm.test.tsx; frontend/src/screens/Initiative/NewInitiativePage.test.tsx |
| FRM-03 | 3 | frontend/src/screens/Frame/DescribeForm.test.tsx; frontend/src/screens/Initiative/NewInitiativePage.test.tsx |
| FRM-04 | 3 | frontend/src/screens/Frame/DescribeForm.test.tsx; frontend/src/screens/Initiative/NewInitiativePage.test.tsx |
| FRM-05 | 4 | frontend/src/screens/Frame/DescribeForm.test.tsx; frontend/src/screens/Frame/FramePage.test.tsx |
| FRM-06 | 4 | frontend/src/screens/Frame/DescribeForm.test.tsx; frontend/src/screens/Frame/FramePage.test.tsx |
| FRM-07 | 5 | frontend/src/screens/Frame/DescribeForm.test.tsx; frontend/src/screens/Initiative/NewInitiativePage.test.tsx |
| FRM-08 | 4 | frontend/src/screens/Frame/DescribeForm.test.tsx; frontend/src/screens/Initiative/NewInitiativePage.test.tsx |
| FRM-09 | 2 | frontend/src/screens/Frame/FramePage.test.tsx; frontend/src/screens/Initiative/NewInitiativePage.test.tsx |
| FRM-10 | 3 | frontend/src/screens/Frame/FramePage.test.tsx; frontend/src/screens/Initiative/NewInitiativePage.test.tsx |
| FRM-11 | 4 | frontend/src/screens/Frame/FramePage.test.tsx; tests/backend/test_frame_review_fixes.py |
| FRM-12 | 3 | frontend/src/screens/Frame/FramePage.test.tsx; frontend/src/ui/Dock/Dock.test.tsx |
| FRM-13 | 1 | frontend/src/screens/Frame/FramePage.test.tsx |
| FRM-14 | 5 | frontend/src/screens/Frame/FramePage.test.tsx; frontend/src/screens/Frame/frameModel.test.ts |
| FRM-15 | 2 | frontend/src/screens/Frame/FramePage.test.tsx; frontend/src/ui/CapabilityTree/CapabilityTree.test.tsx |
| FRM-16 | 6 | frontend/src/screens/Frame/FramePage.test.tsx; frontend/src/ui/Icon/Icon.test.tsx |
| FRM-17 | 5 | frontend/src/screens/Frame/FramePage.test.tsx; tests/backend/test_frame_golden.py |
| FRM-18 | 4 | frontend/src/screens/Frame/FramePage.test.tsx; frontend/src/ui/CapabilityTree/CapabilityTree.test.tsx |
| FRM-19 | 4 | frontend/src/screens/Frame/FramePage.test.tsx; tests/backend/test_discover_approve.py |
| FRM-20 | 2 | frontend/src/screens/Frame/FramePage.test.tsx; tests/backend/test_frame_review_fixes.py |
| FRM-21 | 5 | frontend/src/screens/Frame/FramePage.test.tsx; frontend/src/ui/DownloadMenu/DownloadMenu.test.tsx |
| FRM-22 | 3 | frontend/src/screens/Frame/FramePage.test.tsx; frontend/src/screens/Frame/frameModel.test.ts |
| FRM-23 | 1 | frontend/src/screens/Frame/FramePage.test.tsx |

### 05_Discover_Spec.md

| ID | Test files naming it | Example files |
|---|---|---|
| DIS-01 | 3 | frontend/src/screens/Discover/DiscoverPage.test.tsx; frontend/src/screens/Discover/discoverModel.test.ts |
| DIS-02 | 7 | frontend/src/api/discover.test.ts; frontend/src/screens/Discover/DiscoverPage.test.tsx |
| DIS-03 | 8 | frontend/scripts/look.test.mjs; frontend/src/api/discover.test.ts |
| DIS-04 | 8 | frontend/src/screens/Discover/DiscoverPage.test.tsx; frontend/src/screens/Discover/discoverModel.test.ts |
| DIS-05 | 8 | frontend/src/screens/Discover/DiscoverPage.test.tsx; frontend/src/screens/Discover/discoverModel.test.ts |
| DIS-06 | 5 | frontend/src/api/discover.test.ts; frontend/src/screens/Discover/DiscoverPage.test.tsx |
| DIS-07 | 5 | frontend/src/screens/Discover/DiscoverPage.test.tsx; frontend/src/screens/Discover/NotSuppliedEdit.test.tsx |
| DIS-08 | 11 | frontend/src/screens/Discover/AnalysisRunning.test.tsx; frontend/src/screens/Discover/DiscoverPage.test.tsx |
| DIS-09 | 6 | tests/backend/test_discover_ids.py; tests/backend/test_discover_pipeline_full.py |
| DIS-10 | 16 | frontend/scripts/look.test.mjs; frontend/scripts/style-check.test.mjs |
| DIS-11 | 4 | frontend/src/screens/Discover/ProcessMap.test.tsx; frontend/src/screens/Discover/processMapModel.test.ts |
| DIS-12 | 8 | frontend/src/screens/Discover/ProcessMap.test.tsx; frontend/src/screens/Discover/processMapModel.test.ts |
| DIS-13 | 10 | frontend/src/api/discoverMap.test.ts; frontend/src/screens/Discover/ProcessMap.test.tsx |
| DIS-14 | 10 | frontend/src/api/discoverMap.test.ts; frontend/src/screens/Discover/ProcessMap.test.tsx |
| DIS-15 | 9 | frontend/src/api/discoverMap.test.ts; frontend/src/screens/Discover/StepDetails.test.tsx |
| DIS-16 | 7 | frontend/src/api/discoverMap.test.ts; frontend/src/screens/Discover/StepDetails.test.tsx |
| DIS-17 | 11 | frontend/src/api/discoverMap.test.ts; frontend/src/screens/Discover/StepDetails.test.tsx |
| DIS-18 | 6 | frontend/src/api/discoverMap.test.ts; frontend/src/screens/Discover/StepDetails.test.tsx |
| DIS-19 | 3 | frontend/src/screens/Discover/ProcessMap.test.tsx; frontend/src/screens/Discover/processMapModel.test.ts |
| DIS-20 | 5 | frontend/src/screens/Discover/DiscoverPage.test.tsx; frontend/src/screens/Discover/findings/FindingsTabs.test.tsx |
| DIS-21 | 5 | frontend/src/screens/Discover/findings/FindingsTabs.test.tsx; frontend/src/ui/RaciMatrix/RaciMatrix.keyboard.test.tsx |
| DIS-22 | 5 | frontend/src/screens/Discover/findings/FindingsTabs.test.tsx; frontend/src/ui/RaciMatrix/RaciMatrix.keyboard.test.tsx |
| DIS-23 | 5 | frontend/src/screens/Discover/findings/FindingsTabs.test.tsx; frontend/src/ui/RaciMatrix/RaciMatrix.keyboard.test.tsx |
| DIS-24 | 5 | frontend/src/screens/Discover/findings/FindingsTabs.test.tsx; frontend/src/ui/RaciMatrix/RaciMatrix.keyboard.test.tsx |
| DIS-25 | 5 | frontend/src/screens/Discover/findings/FindingsTabs.test.tsx; tests/backend/test_extract_api.py |
| DIS-26 | 4 | frontend/src/screens/Discover/findings/FindingsTabs.test.tsx; tests/backend/test_extract_api.py |
| DIS-27 | 4 | frontend/src/screens/Discover/findings/FindingsTabs.test.tsx; tests/backend/test_extract_api.py |
| DIS-28 | 6 | frontend/src/screens/Discover/findings/FindingsTabs.test.tsx; frontend/src/ui/DataTable/DataTable.test.tsx |
| DIS-29 | 4 | frontend/src/screens/Discover/findings/FindingsTabs.test.tsx; tests/backend/test_extract_api.py |
| DIS-30 | 4 | frontend/src/screens/Discover/findings/FindingsTabs.test.tsx; tests/backend/test_extract_api.py |
| DIS-31 | 5 | frontend/src/screens/Discover/DiscoverPage.test.tsx; frontend/src/screens/Discover/findings/FindingsTabs.test.tsx |
| DIS-32 | 3 | frontend/src/screens/Discover/findings/FindingsTabs.test.tsx; tests/backend/test_findings_coverage_gaps.py |
| DIS-33 | 4 | frontend/src/screens/Discover/DiscoverPage.test.tsx; frontend/src/screens/Discover/findings/FindingsTabs.test.tsx |
| DIS-34 | 3 | frontend/src/screens/Discover/findings/FindingsTabs.test.tsx; tests/backend/test_findings_coverage_gaps.py |
| DIS-35 | 2 | frontend/src/screens/Discover/findings/FindingsTabs.test.tsx; tests/backend/test_findings_coverage_gaps.py |
| DIS-36 | 0 | **Not tested (no test names it)** |
| DIS-37 | 10 | frontend/src/api/discoverMap.test.ts; frontend/src/screens/Discover/ProcessMap.test.tsx |
| DIS-38 | 3 | frontend/src/screens/Discover/ProcessRefine.test.tsx; frontend/src/ui/RefineDock/RefineDock.test.tsx |
| DIS-39 | 2 | tests/backend/test_discover_pipeline_units.py; tests/backend/test_findings_coverage_gaps.py |
| DIS-40 | 1 | tests/backend/test_discover_pipeline_steps.py |
| DIS-41 | 1 | tests/backend/test_discover_pipeline_steps.py |
| DIS-42 | 3 | tests/backend/test_discover_pipeline_full.py; tests/backend/test_discover_pipeline_stores.py |
| DIS-43 | 3 | frontend/src/screens/Discover/findings/FindingsTabs.test.tsx; tests/backend/test_findings_review_fixes.py |
| DIS-44 | 1 | frontend/src/screens/Discover/findings/FindingsTabs.test.tsx |

### 06_Design_and_Validate_Spec.md

| ID | Test files naming it | Example files |
|---|---|---|
| DSV-01 | 3 | frontend/src/screens/Design/DesignPage.test.tsx; frontend/src/ui/RadioCardGroup/RadioCardGroup.test.tsx |
| DSV-02 | 2 | frontend/src/screens/Design/DesignPage.test.tsx; tests/backend/test_design_a.py |
| DSV-03 | 3 | frontend/src/screens/Design/DesignPage.test.tsx; frontend/src/ui/RadioCardGroup/RadioCardGroup.test.tsx |
| DSV-04 | 2 | frontend/src/screens/Design/DesignPage.test.tsx; tests/backend/test_design_a.py |
| DSV-05 | 2 | frontend/src/screens/Design/DesignPage.test.tsx; tests/backend/test_design_a.py |
| DSV-06 | 2 | frontend/src/screens/Design/DesignPage.test.tsx; tests/backend/test_design_a.py |
| DSV-07 | 2 | frontend/src/screens/Design/DesignPage.test.tsx; tests/backend/test_design_a.py |
| DSV-08 | 3 | frontend/src/screens/Design/DesignPage.test.tsx; tests/backend/test_design_b.py |
| DSV-09 | 3 | frontend/src/screens/Design/DesignPage.test.tsx; tests/backend/test_design_b.py |
| DSV-10 | 3 | frontend/src/screens/Design/DesignPage.test.tsx; tests/backend/test_design_b.py |
| DSV-11 | 3 | frontend/src/screens/Design/DesignPage.test.tsx; frontend/src/ui/FilterChips/FilterChips.test.tsx |
| DSV-12 | 2 | frontend/src/screens/Design/DesignPage.test.tsx; tests/backend/test_design_a.py |
| DSV-13 | 2 | frontend/src/screens/Design/DesignPage.test.tsx; tests/backend/test_design_a.py |
| DSV-14 | 2 | frontend/src/screens/Design/DesignPage.test.tsx; tests/backend/test_design_a.py |
| DSV-15 | 2 | frontend/src/screens/Design/DesignPage.test.tsx; tests/backend/test_design_a.py |
| DSV-16 | 3 | frontend/src/screens/Design/DesignPage.test.tsx; tests/backend/test_design_a.py |
| DSV-17 | 3 | frontend/src/screens/Design/DesignPage.test.tsx; tests/backend/test_design_a.py |
| DSV-18 | 2 | frontend/src/screens/Design/DesignPage.test.tsx; tests/backend/test_design_a.py |
| DSV-19 | 2 | frontend/src/screens/Design/DesignPage.test.tsx; tests/backend/test_design_a.py |
| DSV-20 | 3 | frontend/src/screens/Design/DesignPage.test.tsx; tests/backend/test_design_b.py |
| DSV-21 | 2 | frontend/src/screens/Design/DesignPage.test.tsx; tests/backend/test_design_b.py |
| DSV-22 | 3 | frontend/src/screens/Design/DesignPage.test.tsx; tests/backend/test_design_b.py |
| DSV-23 | 3 | frontend/src/screens/Design/DesignPage.test.tsx; frontend/src/screens/Design/designModel.test.ts |

### 07_Overview_Deliverables_Decide_Deliver_Spec.md

| ID | Test files naming it | Example files |
|---|---|---|
| DCD-01 | 1 | frontend/src/screens/Decide/StubPages.test.tsx |
| DCD-02 | 1 | frontend/src/screens/Decide/StubPages.test.tsx |
| DCD-03 | 1 | frontend/src/screens/Decide/StubPages.test.tsx |
| DCD-04 | 1 | frontend/src/screens/Decide/StubPages.test.tsx |
| DCD-05 | 1 | frontend/src/screens/Decide/StubPages.test.tsx |
| DLV-01 | 1 | frontend/src/screens/Deliverables/DeliverablesPage.test.tsx |
| DLV-02 | 1 | frontend/src/screens/Deliverables/DeliverablesPage.test.tsx |
| DLV-03 | 1 | frontend/src/screens/Deliverables/DeliverablesPage.test.tsx |
| DLV-04 | 1 | frontend/src/screens/Deliverables/DeliverablesPage.test.tsx |
| DLV-05 | 5 | frontend/src/screens/Deliverables/DeliverablesPage.test.tsx; frontend/src/screens/Design/DesignPage.test.tsx |
| DLV-06 | 4 | frontend/src/screens/Deliverables/DeliverablesPage.test.tsx; tests/backend/test_deliverable_docx.py |
| DLV-07 | 3 | frontend/src/screens/Deliverables/DeliverablesPage.test.tsx; tests/backend/test_deliverable_docx.py |
| DLV-08 | 4 | frontend/src/screens/Deliverables/DeliverablesPage.test.tsx; frontend/src/shell/useInitialTab.test.tsx |
| DLV-09 | 4 | tests/backend/test_deliverable_docx.py; tests/backend/test_deliverable_downloads.py |
| OVW-01 | 1 | frontend/src/screens/Overview/OverviewPage.test.tsx |
| OVW-02 | 1 | frontend/src/screens/Overview/OverviewPage.test.tsx |
| OVW-03 | 1 | frontend/src/screens/Overview/OverviewPage.test.tsx |
| OVW-04 | 1 | frontend/src/screens/Overview/OverviewPage.test.tsx |
| OVW-05 | 1 | frontend/src/screens/Overview/OverviewPage.test.tsx |
| OVW-06 | 1 | frontend/src/screens/Overview/OverviewPage.test.tsx |
| RDM-01 | 1 | frontend/src/screens/Decide/StubPages.test.tsx |
| RDM-02 | 1 | frontend/src/screens/Decide/StubPages.test.tsx |
| RDM-03 | 2 | frontend/src/screens/Decide/StubPages.test.tsx; tests/backend/test_deliverables_review.py |
| RDM-04 | 1 | frontend/src/screens/Decide/StubPages.test.tsx |

### 08_User_Management_Skeleton_Spec.md

| ID | Test files naming it | Example files |
|---|---|---|
| USR-01 | 4 | frontend/src/shell/AppShell.test.tsx; frontend/src/ui/DownloadMenu/DownloadMenu.test.tsx |
| USR-02 | 2 | frontend/src/App.test.tsx; frontend/src/shell/AppShell.test.tsx |
| USR-03 | 2 | tests/backend/test_actor.py; tests/backend/test_review.py |
| USR-04 | 2 | tests/backend/test_repository.py; tests/backend/test_repository_hardening.py |
| USR-05 | 12 | tests/backend/test_config.py; tests/backend/test_data_dir_override.py |
| USR-06 | 1 | tests/backend/test_actor.py |

### 10_Reference_Data_Spec.md

| ID | Test files naming it | Example files |
|---|---|---|
| REF-01 | 3 | tests/backend/test_reference_loader.py; tests/backend/test_reference_reload.py |
| REF-02 | 4 | tests/backend/test_preflight.py; tests/backend/test_reference_blocks.py |
| REF-03 | 2 | tests/backend/test_reference_blocks.py; tests/backend/test_reference_loader.py |
| REF-04 | 3 | frontend/src/ui/EvidenceBlock/EvidenceBlock.test.tsx; tests/backend/test_reference_loader.py |
| REF-05 | 3 | tests/backend/test_badges_by_origin.py; tests/backend/test_live_badge.py |
| REF-06 | 4 | tests/backend/test_preflight.py; tests/backend/test_reference_loader.py |
| REF-07 | 3 | tests/backend/test_design_golden.py; tests/backend/test_reference_loader.py |
| REF-08 | 1 | tests/backend/test_reference_loader.py |
| REF-09 | 16 | frontend/src/screens/Discover/NotSuppliedEdit.test.tsx; frontend/src/screens/Overview/OverviewPage.test.tsx |
| REF-10 | 3 | frontend/src/screens/Discover/DiscoverPage.test.tsx; frontend/src/screens/Discover/ProcessMap.test.tsx |

## Stories

| Story | Spec | Test files naming it | Example files |
|---|---|---|---|
| A1 | 02_AI_Service_Spec.md | 21 | tests/backend/test_call_log.py; tests/backend/test_config.py |
| A2 | 02_AI_Service_Spec.md | 35 | frontend/src/screens/Design/DesignPage.test.tsx; frontend/src/screens/Discover/StepDetails.test.tsx |
| A3 | 02_AI_Service_Spec.md | 10 | frontend/src/screens/Design/DesignPage.test.tsx; frontend/src/screens/Frame/FramePage.test.tsx |
| A4 | 02_AI_Service_Spec.md | 32 | frontend/src/screens/Design/DesignPage.test.tsx; frontend/src/screens/Discover/findings/FindingsRefine.test.tsx |
| A5 | 02_AI_Service_Spec.md | 14 | frontend/src/screens/Design/FitGapRefine.test.tsx; frontend/src/screens/Discover/ProcessRefine.test.tsx |
| A6 | 02_AI_Service_Spec.md | 9 | frontend/src/screens/catalogue/entries/swimlaneSynthetic.test.ts; tests/backend/test_discover_ingest.py |
| D1 | 05_Discover_Spec.md | 20 | frontend/src/screens/Discover/DiscoverPage.test.tsx; tests/backend/test_discover_api.py |
| D2 | 05_Discover_Spec.md | 19 | frontend/src/screens/Discover/DiscoverPage.test.tsx; frontend/src/screens/Discover/NotSuppliedEdit.test.tsx |
| D3 | 05_Discover_Spec.md | 22 | frontend/src/screens/Discover/DiscoverPage.test.tsx; frontend/src/screens/Discover/ProcessMap.test.tsx |
| D4 | 05_Discover_Spec.md | 14 | frontend/src/screens/Discover/findings/FindingsTabs.test.tsx; frontend/src/ui/RaciMatrix/RaciMatrix.keyboard.test.tsx |
| D5 | 05_Discover_Spec.md | 7 | frontend/src/screens/Discover/findings/FindingsTabs.test.tsx; frontend/src/screens/Home/homeModel.test.ts |
| D6 | 05_Discover_Spec.md | 6 | frontend/src/screens/Discover/findings/FindingsTabs.test.tsx; frontend/src/screens/Home/HomeScreen.test.tsx |
| D7 | 05_Discover_Spec.md | 0 | **Not tested (no test names it)** |
| F1 | 04_Frame_Spec.md | 14 | frontend/src/screens/Frame/DescribeForm.test.tsx; frontend/src/screens/Frame/FramePage.test.tsx |
| F2 | 04_Frame_Spec.md | 13 | frontend/src/screens/Frame/FramePage.test.tsx; frontend/src/screens/Frame/frameModel.test.ts |
| F3 | 04_Frame_Spec.md | 14 | frontend/src/screens/Frame/DescribeForm.test.tsx; frontend/src/screens/Frame/FramePage.test.tsx |
| F4 | 04_Frame_Spec.md | 19 | frontend/src/screens/Frame/FramePage.test.tsx; frontend/src/screens/Frame/frameModel.test.ts |
| F5 | 04_Frame_Spec.md | 19 | frontend/src/screens/Frame/FramePage.test.tsx; frontend/src/screens/Frame/frameModel.test.ts |
| H1 | 03_Home_Spec.md | 16 | frontend/src/screens/Discover/ProcessMap.test.tsx; frontend/src/screens/Discover/processMapModel.test.ts |
| H2 | 03_Home_Spec.md | 17 | frontend/src/screens/Discover/ProcessMap.test.tsx; frontend/src/screens/Home/HomeScreen.test.tsx |
| H3 | 03_Home_Spec.md | 5 | frontend/src/screens/Discover/processMapModel.test.ts; frontend/src/screens/Home/HomeScreen.test.tsx |
| H4 | 03_Home_Spec.md | 6 | frontend/src/screens/Frame/FramePage.test.tsx; frontend/src/screens/Home/HomeScreen.test.tsx |
| H5 | 03_Home_Spec.md | 6 | frontend/src/screens/Home/HomeScreen.test.tsx; tests/backend/test_discover_derive.py |
| H6 | 03_Home_Spec.md | 12 | frontend/src/screens/Home/HomeScreen.test.tsx; frontend/src/screens/Home/homeModel.test.ts |
| L1 | 07_Overview_Deliverables_Decide_Deliver_Spec.md | 8 | frontend/src/screens/Deliverables/DeliverablesPage.test.tsx; frontend/src/shell/useInitialTab.test.tsx |
| L2 | 07_Overview_Deliverables_Decide_Deliver_Spec.md | 8 | tests/backend/test_deliverable_docx.py; tests/backend/test_deliverable_downloads.py |
| L3 | 07_Overview_Deliverables_Decide_Deliver_Spec.md | 7 | frontend/src/screens/Decide/StubPages.test.tsx; tests/backend/test_deliverables.py |
| O1 | 07_Overview_Deliverables_Decide_Deliver_Spec.md | 4 | frontend/src/screens/Overview/OverviewPage.test.tsx; tests/backend/test_deliverables.py |
| R1 | 10_Reference_Data_Spec.md | 33 | frontend/src/screens/Discover/DiscoverPage.test.tsx; frontend/src/screens/Discover/ProcessRefine.test.tsx |
| R2 | 10_Reference_Data_Spec.md | 10 | frontend/src/api/discoverMap.test.ts; frontend/src/screens/Home/HomeScreen.test.tsx |
| R3 | 10_Reference_Data_Spec.md | 7 | frontend/src/screens/Discover/processMapModel.test.ts; tests/backend/test_discover_derive.py |
| R4 | 10_Reference_Data_Spec.md | 12 | tests/backend/test_discover_golden.py; tests/backend/test_discover_guard.py |
| S-F1 | 01_Foundation_Spec.md | 5 | frontend/src/shell/AppShell.test.tsx; frontend/src/shell/PhaseBar.test.tsx |
| S-F2 | 01_Foundation_Spec.md | 9 | frontend/src/screens/Frame/FramePage.test.tsx; frontend/src/screens/Frame/frameModel.test.ts |
| S-F3 | 01_Foundation_Spec.md | 18 | frontend/src/screens/Decide/StubPages.test.tsx; frontend/src/screens/Deliverables/DeliverablesPage.test.tsx |
| S-F4 | 01_Foundation_Spec.md | 9 | frontend/src/screens/Discover/ProcessMap.test.tsx; frontend/src/screens/Discover/StepDetails.test.tsx |
| S-F5 | 01_Foundation_Spec.md | 10 | frontend/src/screens/Design/DesignPage.test.tsx; frontend/src/screens/Discover/StepDetails.test.tsx |
| S-F6 | 01_Foundation_Spec.md | 28 | tests/backend/test_data_dir_override.py; tests/backend/test_discover_api.py |
| S-F7 | 01_Foundation_Spec.md | 12 | frontend/src/screens/Discover/DiscoverPage.test.tsx; frontend/src/screens/Frame/DescribeForm.test.tsx |
| S-F8 | 01_Foundation_Spec.md | 33 | frontend/scripts/look.test.mjs; frontend/scripts/structure.test.mjs |
| U1 | 08_User_Management_Skeleton_Spec.md | 5 | frontend/src/api/client.test.ts; frontend/src/shell/AppShell.test.tsx |
| U2 | 08_User_Management_Skeleton_Spec.md | 6 | tests/backend/test_actor.py; tests/backend/test_discover_derive.py |
| U3 | 08_User_Management_Skeleton_Spec.md | 8 | tests/backend/test_config.py; tests/backend/test_data_dir_override.py |
| V1 | 06_Design_and_Validate_Spec.md | 5 | frontend/src/screens/Design/DesignPage.test.tsx; frontend/src/ui/RadioCardGroup/RadioCardGroup.test.tsx |
| V2 | 06_Design_and_Validate_Spec.md | 9 | frontend/src/screens/Design/DesignPage.test.tsx; frontend/src/screens/Design/designModel.test.ts |
| V3 | 06_Design_and_Validate_Spec.md | 4 | frontend/src/screens/Design/DesignPage.test.tsx; frontend/src/screens/Design/designModel.test.ts |
| V4 | 06_Design_and_Validate_Spec.md | 8 | frontend/src/screens/Design/DesignPage.test.tsx; frontend/src/screens/Design/FitGapRefine.test.tsx |
| V5 | 06_Design_and_Validate_Spec.md | 5 | frontend/src/screens/Design/DesignPage.test.tsx; frontend/src/screens/Design/designModel.test.ts |
| V6 | 06_Design_and_Validate_Spec.md | 5 | frontend/src/screens/Design/DesignPage.test.tsx; frontend/src/screens/Design/designModel.test.ts |
