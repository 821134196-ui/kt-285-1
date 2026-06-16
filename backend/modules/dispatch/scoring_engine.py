from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Dict, Optional, Tuple
from enum import Enum

from common.models import Engineer, Order
from common.config import settings
from common.utils import calculate_distance, normalize
from modules.engineer.service import EngineerService


class ScoreDimension(str, Enum):
    DISTANCE = "distance"
    SKILL = "skill"
    LOAD = "load"
    DETOUR = "detour"


class DistanceSubDimension(str, Enum):
    STRAIGHT_LINE = "straight_line"
    EXPECTED_TIME = "expected_time"
    SERVICE_AREA = "service_area"


class SkillSubDimension(str, Enum):
    MATCH_COUNT = "match_count"
    SKILL_LEVEL = "skill_level"
    CERTIFICATION = "certification"


class LoadSubDimension(str, Enum):
    CURRENT_LOAD = "current_load"
    DAILY_LIMIT = "daily_limit"
    CONSECUTIVE_ORDERS = "consecutive_orders"


class DetourSubDimension(str, Enum):
    EXISTING_ORDERS = "existing_orders"
    PATH_EFFICIENCY = "path_efficiency"


@dataclass
class SubDimensionScore:
    dimension: ScoreDimension
    sub_dimension: str
    raw_value: float
    normalized_value: float
    weight: float
    weighted_score: float
    explanation: str


@dataclass
class ScoreResult:
    engineer_id: str
    engineer_name: str
    total_score: float
    dimension_scores: Dict[ScoreDimension, float] = field(default_factory=dict)
    sub_dimension_scores: List[SubDimensionScore] = field(default_factory=list)
    score_details: Dict = field(default_factory=dict)


class DispatchScoringEngine:
    def __init__(self):
        self.weights = {
            ScoreDimension.DISTANCE: settings.DISPATCH_DISTANCE_WEIGHT,
            ScoreDimension.SKILL: settings.DISPATCH_SKILL_WEIGHT,
            ScoreDimension.LOAD: settings.DISPATCH_LOAD_WEIGHT,
            ScoreDimension.DETOUR: settings.DISPATCH_DETOUR_WEIGHT,
        }

        self.sub_weights = {
            ScoreDimension.DISTANCE: {
                DistanceSubDimension.STRAIGHT_LINE: 0.6,
                DistanceSubDimension.EXPECTED_TIME: 0.25,
                DistanceSubDimension.SERVICE_AREA: 0.15,
            },
            ScoreDimension.SKILL: {
                SkillSubDimension.MATCH_COUNT: 0.5,
                SkillSubDimension.SKILL_LEVEL: 0.3,
                SkillSubDimension.CERTIFICATION: 0.2,
            },
            ScoreDimension.LOAD: {
                LoadSubDimension.CURRENT_LOAD: 0.5,
                LoadSubDimension.DAILY_LIMIT: 0.3,
                LoadSubDimension.CONSECUTIVE_ORDERS: 0.2,
            },
            ScoreDimension.DETOUR: {
                DetourSubDimension.EXISTING_ORDERS: 0.6,
                DetourSubDimension.PATH_EFFICIENCY: 0.4,
            },
        }

    def calculate_distance_score(
        self,
        order: Order,
        engineer: Engineer,
        all_engineers: List[Engineer],
    ) -> Tuple[float, List[SubDimensionScore]]:
        sub_scores = []
        total = 0.0

        order_lat = order.address_latitude or 0
        order_lon = order.address_longitude or 0

        distances = []
        for eng in all_engineers:
            dist = calculate_distance(
                eng.current_latitude, eng.current_longitude,
                order_lat, order_lon,
            )
            if dist < float("inf"):
                distances.append(dist)

        if not distances:
            distances = [1.0]

        min_dist = min(distances)
        max_dist = max(distances) if len(distances) > 1 else min_dist * 2

        straight_dist = calculate_distance(
            engineer.current_latitude, engineer.current_longitude,
            order_lat, order_lon,
        )
        straight_norm = normalize(straight_dist, min_dist, max_dist, invert=True)
        straight_weighted = straight_norm * self.sub_weights[ScoreDimension.DISTANCE][DistanceSubDimension.STRAIGHT_LINE]
        total += straight_weighted
        sub_scores.append(SubDimensionScore(
            dimension=ScoreDimension.DISTANCE,
            sub_dimension=DistanceSubDimension.STRAIGHT_LINE,
            raw_value=round(straight_dist, 2),
            normalized_value=round(straight_norm, 4),
            weight=self.sub_weights[ScoreDimension.DISTANCE][DistanceSubDimension.STRAIGHT_LINE],
            weighted_score=round(straight_weighted, 4),
            explanation=f"直线距离 {straight_dist:.2f}公里",
        ))

        order_start = order.expected_start_time
        now = datetime.utcnow()
        time_diff_hours = abs((order_start - now).total_seconds() / 3600) if order_start else 0.0

        time_norm = normalize(time_diff_hours, 0, 24, invert=True)
        time_weighted = time_norm * self.sub_weights[ScoreDimension.DISTANCE][DistanceSubDimension.EXPECTED_TIME]
        total += time_weighted
        sub_scores.append(SubDimensionScore(
            dimension=ScoreDimension.DISTANCE,
            sub_dimension=DistanceSubDimension.EXPECTED_TIME,
            raw_value=round(time_diff_hours, 2),
            normalized_value=round(time_norm, 4),
            weight=self.sub_weights[ScoreDimension.DISTANCE][DistanceSubDimension.EXPECTED_TIME],
            weighted_score=round(time_weighted, 4),
            explanation=f"距期望时间 {time_diff_hours:.2f}小时",
        ))

        in_service_area = self._is_in_service_area(order, engineer)
        area_value = 1.0 if in_service_area else 0.3
        area_weighted = area_value * self.sub_weights[ScoreDimension.DISTANCE][DistanceSubDimension.SERVICE_AREA]
        total += area_weighted
        sub_scores.append(SubDimensionScore(
            dimension=ScoreDimension.DISTANCE,
            sub_dimension=DistanceSubDimension.SERVICE_AREA,
            raw_value=area_value,
            normalized_value=area_value,
            weight=self.sub_weights[ScoreDimension.DISTANCE][DistanceSubDimension.SERVICE_AREA],
            weighted_score=round(area_weighted, 4),
            explanation="在服务区域内" if in_service_area else "不在服务区域内",
        ))

        return total, sub_scores

    def calculate_skill_score(
        self,
        order: Order,
        engineer: Engineer,
        engineer_service: EngineerService,
    ) -> Tuple[float, List[SubDimensionScore]]:
        sub_scores = []
        total = 0.0

        required_skills = []
        if order.category and order.category.required_skills:
            required_skills = [s.strip() for s in order.category.required_skills.split(",") if s.strip()]

        engineer_skills = engineer_service.get_skill_codes(engineer.id)
        matched_skills = set(required_skills) & set(engineer_skills)
        match_count = len(matched_skills)
        total_required = len(required_skills) if required_skills else 1

        match_ratio = match_count / total_required
        match_weighted = match_ratio * self.sub_weights[ScoreDimension.SKILL][SkillSubDimension.MATCH_COUNT]
        total += match_weighted
        sub_scores.append(SubDimensionScore(
            dimension=ScoreDimension.SKILL,
            sub_dimension=SkillSubDimension.MATCH_COUNT,
            raw_value=match_count,
            normalized_value=round(match_ratio, 4),
            weight=self.sub_weights[ScoreDimension.SKILL][SkillSubDimension.MATCH_COUNT],
            weighted_score=round(match_weighted, 4),
            explanation=f"技能匹配 {match_count}/{total_required}",
        ))

        level_scores = []
        for tag in engineer.skill_tags:
            if not tag.is_deleted:
                level_map = {"junior": 0.6, "intermediate": 0.8, "senior": 1.0, "expert": 1.0}
                level_scores.append(level_map.get(tag.skill_level, 0.7))

        avg_level = sum(level_scores) / len(level_scores) if level_scores else 0.5
        level_weighted = avg_level * self.sub_weights[ScoreDimension.SKILL][SkillSubDimension.SKILL_LEVEL]
        total += level_weighted
        sub_scores.append(SubDimensionScore(
            dimension=ScoreDimension.SKILL,
            sub_dimension=SkillSubDimension.SKILL_LEVEL,
            raw_value=round(avg_level, 2),
            normalized_value=round(avg_level, 4),
            weight=self.sub_weights[ScoreDimension.SKILL][SkillSubDimension.SKILL_LEVEL],
            weighted_score=round(level_weighted, 4),
            explanation=f"平均技能等级 {avg_level:.2f}",
        ))

        has_cert = any(
            tag.certification_no and not tag.is_deleted
            for tag in engineer.skill_tags
        )
        cert_value = 1.0 if has_cert else 0.7
        cert_weighted = cert_value * self.sub_weights[ScoreDimension.SKILL][SkillSubDimension.CERTIFICATION]
        total += cert_weighted
        sub_scores.append(SubDimensionScore(
            dimension=ScoreDimension.SKILL,
            sub_dimension=SkillSubDimension.CERTIFICATION,
            raw_value=1.0 if has_cert else 0.0,
            normalized_value=cert_value,
            weight=self.sub_weights[ScoreDimension.SKILL][SkillSubDimension.CERTIFICATION],
            weighted_score=round(cert_weighted, 4),
            explanation="持有专业认证" if has_cert else "无专业认证",
        ))

        return total, sub_scores

    def calculate_load_score(
        self,
        order: Order,
        engineer: Engineer,
    ) -> Tuple[float, List[SubDimensionScore]]:
        sub_scores = []
        total = 0.0

        load_ratio = engineer.current_load / engineer.daily_order_limit
        load_norm = normalize(load_ratio, 0, 1, invert=True)
        load_weighted = load_norm * self.sub_weights[ScoreDimension.LOAD][LoadSubDimension.CURRENT_LOAD]
        total += load_weighted
        sub_scores.append(SubDimensionScore(
            dimension=ScoreDimension.LOAD,
            sub_dimension=LoadSubDimension.CURRENT_LOAD,
            raw_value=engineer.current_load,
            normalized_value=round(load_norm, 4),
            weight=self.sub_weights[ScoreDimension.LOAD][LoadSubDimension.CURRENT_LOAD],
            weighted_score=round(load_weighted, 4),
            explanation=f"当前负载 {engineer.current_load}/{engineer.daily_order_limit}",
        ))

        limit_norm = normalize(engineer.daily_order_limit / settings.MAX_ORDER_PER_DAY, 0, 1, invert=False) if settings.MAX_ORDER_PER_DAY > 0 else 0.5
        limit_weighted = limit_norm * self.sub_weights[ScoreDimension.LOAD][LoadSubDimension.DAILY_LIMIT]
        total += limit_weighted
        sub_scores.append(SubDimensionScore(
            dimension=ScoreDimension.LOAD,
            sub_dimension=LoadSubDimension.DAILY_LIMIT,
            raw_value=engineer.daily_order_limit,
            normalized_value=round(limit_norm, 4),
            weight=self.sub_weights[ScoreDimension.LOAD][LoadSubDimension.DAILY_LIMIT],
            weighted_score=round(limit_weighted, 4),
            explanation=f"日接单上限 {engineer.daily_order_limit}",
        ))

        consecutive_value = 1.0
        consecutive_weighted = consecutive_value * self.sub_weights[ScoreDimension.LOAD][LoadSubDimension.CONSECUTIVE_ORDERS]
        total += consecutive_weighted
        sub_scores.append(SubDimensionScore(
            dimension=ScoreDimension.LOAD,
            sub_dimension=LoadSubDimension.CONSECUTIVE_ORDERS,
            raw_value=0.0,
            normalized_value=consecutive_value,
            weight=self.sub_weights[ScoreDimension.LOAD][LoadSubDimension.CONSECUTIVE_ORDERS],
            weighted_score=round(consecutive_weighted, 4),
            explanation="连续接单舒适度",
        ))

        return total, sub_scores

    def calculate_detour_score(
        self,
        order: Order,
        engineer: Engineer,
        engineer_orders: List[Order],
    ) -> Tuple[float, List[SubDimensionScore]]:
        sub_scores = []
        total = 0.0

        existing_count = len(engineer_orders)
        count_value = 1.0 if existing_count == 0 else max(0.3, 1.0 - existing_count * 0.15)

        count_weighted = count_value * self.sub_weights[ScoreDimension.DETOUR][DetourSubDimension.EXISTING_ORDERS]
        total += count_weighted
        sub_scores.append(SubDimensionScore(
            dimension=ScoreDimension.DETOUR,
            sub_dimension=DetourSubDimension.EXISTING_ORDERS,
            raw_value=existing_count,
            normalized_value=round(count_value, 4),
            weight=self.sub_weights[ScoreDimension.DETOUR][DetourSubDimension.EXISTING_ORDERS],
            weighted_score=round(count_weighted, 4),
            explanation=f"已有 {existing_count} 个待完成订单",
        ))

        order_lat = order.address_latitude or 0
        order_lon = order.address_longitude or 0

        engineer_lat = engineer.current_latitude
        engineer_lon = engineer.current_longitude

        if engineer_orders:
            total_detour = 0.0
            for eng_order in engineer_orders:
                if eng_order.address_latitude and eng_order.address_longitude:
                    detour = calculate_distance(
                        engineer_lat, engineer_lon,
                        eng_order.address_latitude, eng_order.address_longitude,
                    )
                    total_detour += detour
            avg_detour = total_detour / len(engineer_orders)
        else:
            avg_detour = 0.0

        direct_dist = calculate_distance(engineer_lat, engineer_lon, order_lat, order_lon)
        efficiency = 1.0 if direct_dist == 0 else max(0.0, 1.0 - (avg_detour / (direct_dist + 0.001)))
        efficiency_norm = normalize(efficiency, 0, 1, invert=False)
        efficiency_weighted = efficiency_norm * self.sub_weights[ScoreDimension.DETOUR][DetourSubDimension.PATH_EFFICIENCY]
        total += efficiency_weighted
        sub_scores.append(SubDimensionScore(
            dimension=ScoreDimension.DETOUR,
            sub_dimension=DetourSubDimension.PATH_EFFICIENCY,
            raw_value=round(efficiency, 4),
            normalized_value=round(efficiency_norm, 4),
            weight=self.sub_weights[ScoreDimension.DETOUR][DetourSubDimension.PATH_EFFICIENCY],
            weighted_score=round(efficiency_weighted, 4),
            explanation=f"路径效率 {efficiency:.2%}",
        ))

        return total, sub_scores

    def score_engineer(
        self,
        order: Order,
        engineer: Engineer,
        all_engineers: List[Engineer],
        engineer_service: EngineerService,
        engineer_orders: List[Order],
    ) -> ScoreResult:
        dimension_scores = {}
        all_sub_scores = []

        distance_score, distance_subs = self.calculate_distance_score(order, engineer, all_engineers)
        dimension_scores[ScoreDimension.DISTANCE] = distance_score
        all_sub_scores.extend(distance_subs)

        skill_score, skill_subs = self.calculate_skill_score(order, engineer, engineer_service)
        dimension_scores[ScoreDimension.SKILL] = skill_score
        all_sub_scores.extend(skill_subs)

        load_score, load_subs = self.calculate_load_score(order, engineer)
        dimension_scores[ScoreDimension.LOAD] = load_score
        all_sub_scores.extend(load_subs)

        detour_score, detour_subs = self.calculate_detour_score(order, engineer, engineer_orders)
        dimension_scores[ScoreDimension.DETOUR] = detour_score
        all_sub_scores.extend(detour_subs)

        total = sum(
            dimension_scores[d] * self.weights[d]
            for d in ScoreDimension
        )

        score_details = {
            "dimension_weights": {d.value: round(self.weights[d], 4) for d in ScoreDimension},
            "dimension_scores": {d.value: round(dimension_scores[d], 4) for d in ScoreDimension},
        }

        return ScoreResult(
            engineer_id=engineer.id,
            engineer_name=engineer.name,
            total_score=round(total, 4),
            dimension_scores=dimension_scores,
            sub_dimension_scores=all_sub_scores,
            score_details=score_details,
        )

    def _is_in_service_area(self, order: Order, engineer: Engineer) -> bool:
        if not order.address_city or not order.address_district:
            return True

        for area in engineer.service_areas:
            if area.is_deleted:
                continue
            if area.city == order.address_city and area.district == order.address_district:
                return True
            if area.city == order.address_city and not area.district:
                return True

        return False
