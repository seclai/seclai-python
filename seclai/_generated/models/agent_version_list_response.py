from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.agent_version_promotion_response import AgentVersionPromotionResponse
    from ..models.agent_version_response import AgentVersionResponse
    from ..models.pagination_response import PaginationResponse


T = TypeVar("T", bound="AgentVersionListResponse")


@_attrs_define
class AgentVersionListResponse:
    """
    Attributes:
        data (list[AgentVersionResponse]): Versions, newest first.
        pagination (PaginationResponse): Pagination information.
        live_promotion (AgentVersionPromotionResponse | None | Unset): How the live version went live.
    """

    data: list[AgentVersionResponse]
    pagination: PaginationResponse
    live_promotion: AgentVersionPromotionResponse | None | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.agent_version_promotion_response import (
            AgentVersionPromotionResponse,
        )

        data = []
        for data_item_data in self.data:
            data_item = data_item_data.to_dict()
            data.append(data_item)

        pagination = self.pagination.to_dict()

        live_promotion: dict[str, Any] | None | Unset
        if isinstance(self.live_promotion, Unset):
            live_promotion = UNSET
        elif isinstance(self.live_promotion, AgentVersionPromotionResponse):
            live_promotion = self.live_promotion.to_dict()
        else:
            live_promotion = self.live_promotion

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "data": data,
                "pagination": pagination,
            }
        )
        if live_promotion is not UNSET:
            field_dict["live_promotion"] = live_promotion

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.agent_version_promotion_response import (
            AgentVersionPromotionResponse,
        )
        from ..models.agent_version_response import AgentVersionResponse
        from ..models.pagination_response import PaginationResponse

        d = dict(src_dict)
        data = []
        _data = d.pop("data")
        for data_item_data in _data:
            data_item = AgentVersionResponse.from_dict(data_item_data)

            data.append(data_item)

        pagination = PaginationResponse.from_dict(d.pop("pagination"))

        def _parse_live_promotion(
            data: object,
        ) -> AgentVersionPromotionResponse | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                live_promotion_type_0 = AgentVersionPromotionResponse.from_dict(data)

                return live_promotion_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(AgentVersionPromotionResponse | None | Unset, data)

        live_promotion = _parse_live_promotion(d.pop("live_promotion", UNSET))

        agent_version_list_response = cls(
            data=data,
            pagination=pagination,
            live_promotion=live_promotion,
        )

        agent_version_list_response.additional_properties = d
        return agent_version_list_response

    @property
    def additional_keys(self) -> list[str]:
        return list(self.additional_properties.keys())

    def __getitem__(self, key: str) -> Any:
        return self.additional_properties[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self.additional_properties[key] = value

    def __delitem__(self, key: str) -> None:
        del self.additional_properties[key]

    def __contains__(self, key: str) -> bool:
        return key in self.additional_properties
