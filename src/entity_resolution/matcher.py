import json
from typing import List, Dict, Any, Tuple, Set
from rapidfuzz import fuzz
from src.models.canonical import CanonicalRecord
from src.utils.logger import logger
from src.utils.constants import CONFIG_PATH

class EntityResolver:
    def __init__(self) -> None:
        self.weights = {}
        self.threshold = 0.85
        self._load_config()

    def _load_config(self) -> None:
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                config = json.load(f)
                er_config = config.get("entity_resolution", {})
                self.weights = er_config.get("weights", {
                    "email": 0.50,
                    "phone": 0.20,
                    "linkedin": 0.10,
                    "github": 0.05,
                    "name": 0.15
                })
                self.threshold = er_config.get("threshold", 0.85)
        except Exception as e:
            logger.error(f"Failed to load entity resolution config: {e}")

    def _clean_handle(self, url: str) -> str:
        """Helper to extract username handles from social URLs."""
        if not url:
            return ""
        # Remove protocol, www., domain
        cleaned = url.lower().strip()
        cleaned = cleaned.replace("https://", "").replace("http://", "").replace("www.", "")
        cleaned = cleaned.replace("linkedin.com/in/", "").replace("github.com/", "")
        return cleaned.rstrip("/")

    def calculate_similarity(self, a: CanonicalRecord, b: CanonicalRecord) -> Tuple[float, Dict[str, Any]]:
        """Calculates a normalized similarity score between two candidate records.
           Returns the score and an explanation dictionary.
        """
        score_details = {}
        total_weight = 0.0
        weighted_score_sum = 0.0

        # 1. Email check
        a_emails = {e.value for e in a.emails if e.value}
        b_emails = {e.value for e in b.emails if e.value}
        if a_emails and b_emails:
            weight = self.weights.get("email", 0.50)
            # Exact intersection check
            has_match = len(a_emails.intersection(b_emails)) > 0
            score = 1.0 if has_match else 0.0
            score_details["email"] = {"score": score, "weight": weight, "contribution": score * weight}
            weighted_score_sum += score * weight
            total_weight += weight

        # 2. Phone check
        def _get_phone_sig(phone: str) -> str:
            digits = "".join(c for c in phone if c.isdigit())
            return digits[-10:] if len(digits) >= 10 else digits

        a_phones = {_get_phone_sig(p.value) for p in a.phones if p.value}
        b_phones = {_get_phone_sig(p.value) for p in b.phones if p.value}
        if a_phones and b_phones:
            weight = self.weights.get("phone", 0.20)
            has_match = len(a_phones.intersection(b_phones)) > 0
            score = 1.0 if has_match else 0.0
            score_details["phone"] = {"score": score, "weight": weight, "contribution": score * weight}
            weighted_score_sum += score * weight
            total_weight += weight

        # 3. LinkedIn check
        a_li = a.metadata.get("linkedin_url")
        b_li = b.metadata.get("linkedin_url")
        if a_li and b_li:
            weight = self.weights.get("linkedin", 0.10)
            has_match = self._clean_handle(a_li) == self._clean_handle(b_li)
            score = 1.0 if has_match else 0.0
            score_details["linkedin"] = {"score": score, "weight": weight, "contribution": score * weight}
            weighted_score_sum += score * weight
            total_weight += weight

        # 4. GitHub check
        a_gh = a.metadata.get("github_url")
        b_gh = b.metadata.get("github_url")
        if a_gh and b_gh:
            weight = self.weights.get("github", 0.05)
            has_match = self._clean_handle(a_gh) == self._clean_handle(b_gh)
            score = 1.0 if has_match else 0.0
            score_details["github"] = {"score": score, "weight": weight, "contribution": score * weight}
            weighted_score_sum += score * weight
            total_weight += weight

        # 5. Name fuzzy check
        a_name = a.name.value if a.name and a.name.value else None
        b_name = b.name.value if b.name and b.name.value else None
        if a_name and b_name:
            weight = self.weights.get("name", 0.15)
            # Compute token sort ratio to handle middle name variations and ordering
            fuzz_score = fuzz.token_sort_ratio(a_name, b_name) / 100.0
            score_details["name"] = {"score": fuzz_score, "weight": weight, "contribution": fuzz_score * weight}
            weighted_score_sum += fuzz_score * weight
            total_weight += weight

        if total_weight == 0.0:
            return 0.0, {"reason": "No overlapping attributes to compare."}

        # Normalize score
        final_score = weighted_score_sum / total_weight
        explanation = {
            "score_details": score_details,
            "total_available_weight": total_weight,
            "final_score": final_score,
            "threshold": self.threshold,
            "decision": "MATCH" if final_score >= self.threshold else "NO_MATCH"
        }
        return final_score, explanation

    def resolve_groups(self, records: List[CanonicalRecord]) -> List[List[CanonicalRecord]]:
        """Groups candidate records into matches using a disjoint set data structure."""
        n = len(records)
        parent = list(range(n))

        def find(i):
            if parent[i] == i:
                return i
            parent[i] = find(parent[i])
            return parent[i]

        def union(i, j):
            root_i = find(i)
            root_j = find(j)
            if root_i != root_j:
                parent[root_i] = root_j

        # Compare all pairs
        for i in range(n):
            for j in range(i + 1, n):
                score, explanation = self.calculate_similarity(records[i], records[j])
                if score >= self.threshold:
                    a_name = records[i].name.value if records[i].name else "Unknown"
                    b_name = records[j].name.value if records[j].name else "Unknown"
                    logger.info(
                        f"Matched Candidate '{a_name}' with '{b_name}'. "
                        f"Score: {score:.3f}. Explanation: {json.dumps(explanation['score_details'])}"
                    )
                    union(i, j)

        # Collect groups
        groups_dict: Dict[int, List[CanonicalRecord]] = {}
        for i in range(n):
            root = find(i)
            if root not in groups_dict:
                groups_dict[root] = []
            groups_dict[root].append(records[i])

        logger.info(f"Entity resolution resolved {len(records)} records into {len(groups_dict)} distinct candidate(s).")
        return list(groups_dict.values())
