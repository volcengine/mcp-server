"""Request schemas for SMS APIs, without drafts or client interaction state."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Channel = Literal["CN_OTP", "CN_NTC", "CN_MKT"]
OverseasChannel = Literal["I18N_OTP", "I18N_MKT"]
AnyChannel = Literal["CN_OTP", "CN_NTC", "CN_MKT", "I18N_OTP", "I18N_MKT"]
SmsProduct = Literal["sms", "sms_intl"]
SmsOnboardingProduct = Literal["sms", "sms_intl", "all"]
SelectedSmsProducts = Annotated[list[SmsProduct], Field(min_length=1, max_length=2)]
Mobile = Annotated[str, Field(pattern=r"^1[3-9][0-9]{9}$")]
OverseasMobile = Annotated[str, Field(pattern=r"^(?:\+|00)[1-9][0-9]{5,14}$")]
SenderId = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-](?:[A-Za-z0-9_ -]{0,13}[A-Za-z0-9_-])?$")]
Text = Annotated[str, Field(min_length=1)]


def _omit_generated_titles(schema: dict, model: type[BaseModel]) -> None:
    """SMS 输入声明内联后避免重复显示模型名和字段名，保留作者指定的标题及所有约束。"""
    if not model.model_config.get("title") and not model.model_config.get("model_title_generator"):
        schema.pop("title", None)
    if model.model_config.get("field_title_generator"):
        return
    properties = schema.get("properties", {})
    for name, field in model.model_fields.items():
        if field.title is None and field.field_title_generator is None and field.json_schema_extra is None:
            prop = properties.get(field.alias or name)
            if prop is not None:
                prop.pop("title", None)


class ApiModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid", populate_by_name=True, hide_input_in_errors=True,
        json_schema_extra=_omit_generated_titles,
    )

    def payload(self) -> dict:
        return self.model_dump(by_alias=True, exclude_none=True)

class PreviewConfirmation(ApiModel):
    """PreviewConfirmation 绑定预览的到期时间与服务端签名。"""

    expires_at: Annotated[int, Field(strict=True, gt=0)]
    signature: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class MaterialFile(ApiModel):
    file_type: int = Field(alias="fileType", ge=0, le=19)
    file_content: str = Field(
        alias="fileContent", repr=False, description="短信材料接口接受的文件引用；不是 MCP fileId"
    )
    file_suffix: str | None = Field(None, alias="fileSuffix")


class BusinessInfo(ApiModel):
    business_certificate_type: Literal[1, 4, 6, 7] = Field(alias="businessCertificateType")
    business_certificate_name: Text = Field(alias="businessCertificateName")
    unified_social_credit_identifier: Text = Field(
        alias="unifiedSocialCreditIdentifier", repr=False
    )
    legal_person_name: Text = Field(alias="legalPersonName", repr=False)
    business_certificate: MaterialFile | None = Field(None, alias="businessCertificate")
    validity_start: str = Field(alias="businessCertificateValidityPeriodStart")
    validity_end: str = Field(alias="businessCertificateValidityPeriodEnd")


class PersonInfo(ApiModel):
    certificate_type: Literal[0, 1, 2, 3, 4, 9] = Field(alias="certificateType")
    person_name: str = Field(alias="personName", repr=False)
    person_id_card: str = Field(alias="personIDCard", repr=False)
    person_mobile: str | None = Field(None, alias="personMobile", repr=False)
    person_certificate: list[MaterialFile] | None = Field(
        None, alias="personCertificate", repr=False
    )


class QualificationApplication(ApiModel):
    purpose: Literal[1, 2]
    material_name: str = Field(alias="materialName", min_length=1, max_length=20)
    business_info: BusinessInfo = Field(alias="businessInfo")
    operator_person: PersonInfo = Field(alias="operatorPerson")
    responsible_person_info: PersonInfo = Field(alias="responsiblePersonInfo")
    same_operator: bool = Field(alias="sameOperator")
    business_check_ticket: str | None = Field(None, alias="businessCheckTicket", repr=False)
    operator_check_ticket: str | None = Field(None, alias="operatorCheckTicket", repr=False)
    responsible_check_ticket: str | None = Field(None, alias="responsibleCheckTicket", repr=False)
    legal_person: PersonInfo | None = Field(None, alias="legalPerson")
    legal_check_ticket: str | None = Field(None, alias="legalCheckTicket", repr=False)
    power_of_attorney: list[MaterialFile] | None = Field(None, alias="powerOfAttorney")
    other_materials: list[MaterialFile] | None = Field(None, alias="otherMaterials")
    effect_signatures: list[str] | None = Field(None, alias="effectSignatures")
    authorizer: str | None = None
    authorizee: str | None = None


class AppIcp(ApiModel):
    app_icp_filling: str | None = Field(None, alias="appIcpFilling")
    app_icp_file_list: list[MaterialFile] | None = Field(None, alias="appIcpFileList")


class Trademark(ApiModel):
    trademark_cn: str | None = Field(None, alias="trademarkCn")
    trademark_en: str | None = Field(None, alias="trademarkEn")
    trademark_number: str | None = Field(None, alias="trademarkNumber")
    trademark_file_list: list[MaterialFile] | None = Field(None, alias="trademarkFileList")


class SignatureApplication(ApiModel):
    content: Text
    purpose: Literal[1, 2]
    qualification_id: int = Field(alias="signatureIdentificationID", gt=0)
    source: int
    sub_accounts: list[str] | None = Field(None, alias="subAccounts")
    channel_types: list[Channel] | None = Field(None, alias="channelTypes")
    description: str | None = Field(None, alias="desc")
    domain: str | None = None
    scene: str | None = None
    project_name: str | None = Field(None, alias="projectName")
    app_icp: AppIcp | None = Field(None, alias="appIcp")
    trademark: Trademark | None = None
    upload_file_list: list[MaterialFile] | None = Field(None, alias="uploadFileList")
    is_limit_sub_account: Literal[0, 1] | None = Field(None, alias="isLimitSubAccount")
    origin: Literal["vconsole"] | None = Field(None, alias="from")


class TemplateParameter(ApiModel):
    name: Text
    param_type: Literal[1, 2, 3, 4, 5] = Field(alias="paramType")

    @field_validator("param_type", mode="before")
    @classmethod
    def integer_type(cls, value):
        if type(value) is not int:
            raise ValueError("paramType 必须是整数")
        return value


class TemplateTrafficBinding(ApiModel):
    name: Text
    param_type: Literal[2, 3] = Field(alias="paramType")
    id: int = Field(gt=0, strict=True)
    content: str | None = Field(None, repr=False)

    @field_validator("param_type", mode="before")
    @classmethod
    def integer_type(cls, value):
        if type(value) is not int:
            raise ValueError("paramType 必须是整数")
        return value

class ShortUrlConfig(ApiModel):
    is_enabled: Literal["0", "1"] | None = Field(None, alias="isEnabled")
    belong: str | None = None
    is_need_click_details: Literal["0", "1"] | None = Field(None, alias="isNeedClickDetails")
    ua_check_strategy: int | None = Field(None, alias="uaCheckStrategy", strict=True)


class TemplateApplication(ApiModel):
    name: Text
    content: Text
    channel_type: Channel = Field(alias="channelType")
    area: Literal["cn"] = "cn"
    signatures: list[str] | None = None
    sub_accounts: list[str] | None = Field(None, alias="subAccounts")
    template_params: list[TemplateParameter] | None = Field(None, alias="templateParams")
    description: str | None = Field(None, alias="desc")
    project: str | None = None
    short_url_config: ShortUrlConfig | None = Field(None, alias="shortUrlConfig")
    template_traffic_driving: list[list[TemplateTrafficBinding]] | None = Field(
        None, alias="templateTrafficDriving"
    )


class BatchTask(ApiModel):
    sub_account: Text = Field(alias="subAccount")
    name: Text
    signature: Text
    template_id: Text = Field(alias="templateId")
    file_url: Text = Field(alias="fileUrl", description="GetUploadTosURL 返回的 file 对象 Key")
    scheduled: bool
    send_time: int = Field(
        alias="sendTime",
        ge=0,
        description="短信 API 的发送时间；立即发送传 0，定时发送使用 Unix 秒",
    )
    content: str | None = Field(None, repr=False, description="模板声明 TaskFields 时的任务级正文")
    idempotency_key: Text = Field(
        alias="idempotencyKey", description="由客户端为同一确认后的任务保留稳定标识，未知结果勿换键重建"
    )

    @model_validator(mode="after")
    def validate_schedule(self):
        if self.scheduled and self.send_time == 0:
            raise ValueError("定时任务必须提供发送时间")
        if not self.scheduled and self.send_time != 0:
            raise ValueError("立即发送任务的 sendTime 必须为 0")
        return self


class SmsSendRequest(ApiModel):
    """SmsSendRequest 承载用户在对话中明确确认的单条发送参数。"""

    sub_account: Text = Field(alias="subAccount")
    signature: Text
    template_id: Text = Field(alias="templateId")
    mobiles: Annotated[list[Mobile], Field(min_length=1, max_length=1)] = Field(
        repr=False, description="自然语言单条发送仅允许一个收件号码"
    )
    template_params: dict[str, str] = Field(default_factory=dict, alias="templateParams", repr=False)


class OverseasShortUrlConfig(ApiModel):
    is_enabled: Literal["0", "1"] | None = Field(None, alias="isEnabled")
    is_need_click_details: Literal["0", "1"] | None = Field(None, alias="isNeedClickDetails")


class OverseasTemplateApplication(ApiModel):
    """OverseasTemplateApplication 承载国际/港澳台短信模板申请参数（area 固定 overseas，无需签名）。"""

    sub_account: Text = Field(alias="subAccount")
    name: Text
    channel_type: OverseasChannel = Field(alias="channelType")
    content: Text = Field(repr=False)
    area: Literal["overseas"] = "overseas"
    description: str | None = Field(None, alias="desc")
    short_url_config: OverseasShortUrlConfig | None = Field(None, alias="shortUrlConfig")


class OverseasSmsSendRequest(ApiModel):
    """OverseasSmsSendRequest 承载用户在对话中明确确认的国际/港澳台短信单发参数。"""

    sub_account: Text = Field(alias="subAccount")
    template_id: Text = Field(alias="templateId")
    mobiles: Annotated[list[OverseasMobile], Field(min_length=1, max_length=200)] = Field(
        repr=False, description="国际/港澳台收件号码列表（E.164 格式，单次最多 200 个，拒绝 +86）"
    )
    template_params: dict[str, str] = Field(default_factory=dict, alias="templateParams", repr=False)
    from_sender: SenderId | None = Field(None, alias="from", description="可选，本次测试指定的 Sender ID。目的地报备记录按账号汇总。")
    signature: Text | None = Field(None, alias="sign", description="可选，附带品牌签名")

    @field_validator("mobiles")
    @classmethod
    def validate_overseas_mobiles(cls, values: list[str]) -> list[str]:
        seen: set[str] = set()
        for raw in values:
            normalized = "+" + raw[2:] if raw.startswith("00") else raw
            if normalized.startswith("+86"):
                raise ValueError("检测到 +86 中国大陆号码，请使用国内短信发送流程")
            if normalized in seen:
                raise ValueError("收件人列表中存在重复手机号")
            seen.add(normalized)
        return values
