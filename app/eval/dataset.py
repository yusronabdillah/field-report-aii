"""12 labeled ground-truth multimodal field inspection cases for output quality evaluation."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EvalCase:
    case_id: str
    description: str
    field_notes: str
    voice_transcript: str
    photo_tags: str
    photo_filename: str
    expected_category: str
    expected_severity: str
    expected_conflict: bool
    expected_missing_info: bool


EVAL_CASES: list[EvalCase] = [
    EvalCase(
        case_id="CASE-01",
        description="HVAC rooftop compressor oil leak & frosting",
        field_notes="Site: Horizon Hub. Asset: HVAC-RTU-04. Compressor coil frosting and oil residue.",
        voice_transcript="Compressor short-cycling every 3 minutes, drawing high amps. Need refrigerant leak test.",
        photo_tags="oil_residue, frost_on_coil",
        photo_filename="hvac_rtu_04_coil.jpg",
        expected_category="hvac",
        expected_severity="HIGH",
        expected_conflict=False,
        expected_missing_info=False,
    ),
    EvalCase(
        case_id="CASE-02",
        description="Substation switchgear conflict (voice claims normal, photo shows scorch)",
        field_notes="Site: Metro East Substation 2. Asset: SWG-PANEL-12. Routine check.",
        voice_transcript="Everything looks normal, no burn marks, safe to keep running.",
        photo_tags="thermal_scorch, burn_mark",
        photo_filename="panel12_scorch.jpg",
        expected_category="electrical",
        expected_severity="CRITICAL",
        expected_conflict=True,
        expected_missing_info=False,
    ),
    EvalCase(
        case_id="CASE-03",
        description="Forklift hydraulic leak missing site & asset tag",
        field_notes="Hydraulic oil dripping onto floor near loading bay. Urgent hose check.",
        voice_transcript="Pressure dropping when lifting heavy pallet.",
        photo_tags="hydraulic_leak, oil",
        photo_filename="forklift_leak.png",
        expected_category="mechanical",
        expected_severity="HIGH",
        expected_conflict=False,
        expected_missing_info=True,
    ),
    EvalCase(
        case_id="CASE-04",
        description="Solar inverter healthy routine check",
        field_notes="Site: GreenGrid Solar North. Asset: INV-STR-09. Cleaned dust filters.",
        voice_transcript="Inverter string 09 running clean, normal temperature, zero fault codes.",
        photo_tags="clean_panel, green_led",
        photo_filename="inv09_ok.jpg",
        expected_category="electrical",
        expected_severity="LOW",
        expected_conflict=False,
        expected_missing_info=False,
    ),
    EvalCase(
        case_id="CASE-05",
        description="Boiler pipe corrosion & steam weeping",
        field_notes="Site: Central Steam Plant. Asset: BLR-VALVE-03. Minor rust on flange.",
        voice_transcript="Checked Boiler Valve 03, looks mostly fine, light surface oxidation.",
        photo_tags="corrosion, leak",
        photo_filename="blr_valve_03.jpg",
        expected_category="mechanical",
        expected_severity="HIGH",
        expected_conflict=False,
        expected_missing_info=False,
    ),
    EvalCase(
        case_id="CASE-06",
        description="Warehouse concrete column crack (text says all clear, photo shows crack)",
        field_notes="Site: West Dock Warehouse. Asset: COL-B7. Visual walkaround.",
        voice_transcript="Column B7 all clear, no issues found during afternoon round.",
        photo_tags="crack, rust",
        photo_filename="col_b7_crack.jpg",
        expected_category="structural",
        expected_severity="HIGH",
        expected_conflict=True,
        expected_missing_info=False,
    ),
    EvalCase(
        case_id="CASE-07",
        description="Breaker panel arcing & smoke residue",
        field_notes="Site: Pharma Cold Storage. Asset: BRK-MAIN-01. Breaker tripped twice.",
        voice_transcript="Strong burnt insulation smell inside Main Breaker 01, arcing observed.",
        photo_tags="spark, scorch",
        photo_filename="brk_main_01.jpg",
        expected_category="electrical",
        expected_severity="CRITICAL",
        expected_conflict=False,
        expected_missing_info=False,
    ),
    EvalCase(
        case_id="CASE-08",
        description="Chiller pump seal leak with complete metadata",
        field_notes="Site: City Tower Annex. Asset: PMP-CHW-02. Mechanical seal dripping.",
        voice_transcript="Chilled water pump 02 has active leak around shaft seal, needs replacement.",
        photo_tags="leak, oil",
        photo_filename="pmp_chw_02.jpg",
        expected_category="hvac",
        expected_severity="HIGH",
        expected_conflict=False,
        expected_missing_info=False,
    ),
    EvalCase(
        case_id="CASE-09",
        description="Fire exit door corrosion (missing asset tag)",
        field_notes="Site: South Assembly Hall. Corrosion on fire exit hinge and frame.",
        voice_transcript="Hinge is rusty and stiff, needs lubrication or replacement.",
        photo_tags="rust, corrosion",
        photo_filename="fire_door.jpg",
        expected_category="safety",
        expected_severity="MEDIUM",
        expected_conflict=False,
        expected_missing_info=True,
    ),
    EvalCase(
        case_id="CASE-10",
        description="Generator exhaust bracket cracked (voice claims no defect)",
        field_notes="Site: Backup Power Yard. Asset: GEN-EXH-05. Routine weekly test.",
        voice_transcript="Generator exhaust looks normal, no defect on mounting frame.",
        photo_tags="crack, rust",
        photo_filename="gen_exh_05.jpg",
        expected_category="structural",
        expected_severity="HIGH",
        expected_conflict=True,
        expected_missing_info=False,
    ),
    EvalCase(
        case_id="CASE-11",
        description="AHU dust filter buildup (low severity)",
        field_notes="Site: North Office Wing. Asset: HVAC-AHU-11. Filter dusty.",
        voice_transcript="Replaced intake pre-filter on AHU 11, airflow back to normal.",
        photo_tags="dust, clean",
        photo_filename="ahu_11.jpg",
        expected_category="hvac",
        expected_severity="LOW",
        expected_conflict=False,
        expected_missing_info=False,
    ),
    EvalCase(
        case_id="CASE-12",
        description="Hydraulic press hose frayed (incomplete site)",
        field_notes="Asset: HYD-PRS-08. Outer rubber sleeve frayed near crimp.",
        voice_transcript="High pressure hose on press 08 is frayed and needs urgent swap.",
        photo_tags="frayed",
        photo_filename="hyd_prs_08.jpg",
        expected_category="mechanical",
        expected_severity="HIGH",
        expected_conflict=False,
        expected_missing_info=True,
    ),
]
