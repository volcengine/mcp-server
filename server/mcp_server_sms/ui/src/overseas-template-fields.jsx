import React from 'react';
import { Alert, Form, Input, Select } from '@arco-design/web-react';

export const overseasChannels = [
  { value: 'I18N_MKT', label: '国际营销短信' },
  { value: 'I18N_OTP', label: '国际验证码短信' },
];

// 仅供即时展示的本地估算，排除尚未替换的变量，不承诺实际计费结果。
const gsmBasic = new Set('@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !"#¤%&\'()*+,-./0123456789:;<=>?¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà');
const gsmExtended = new Set('\f^{}\\[~]|€');
export function templateEstimate(content) {
  const fixed = content.replace(/\$\{[^{}]*\}/g, '');
  const gsm = [...fixed].every(character => gsmBasic.has(character) || gsmExtended.has(character));
  const units = gsm ? [...fixed].reduce((total, c) => total + (gsmExtended.has(c) ? 2 : 1), 0) : fixed.length;
  return { characters: content.length, segments: !units ? 0 : units <= (gsm ? 160 : 70) ? 1 : Math.ceil(units / (gsm ? 153 : 67)) };
}

export function OverseasTemplateFields({ values, groups, currentGroup, locked, errors, update }) {
  const estimate = templateEstimate(values.content);
  const blank = /^\s|\s$/.test(values.content);
  const item = (field, label, required, child) => <Form.Item layout="vertical" label={label} required={required}
    validateStatus={errors[field] ? 'error' : undefined} help={errors[field]}>
    <div data-validation-field={field}>{child}</div>
  </Form.Item>;
  return <div className="intl-template-workspace">
    <div className="intl-template-fields">
      {currentGroup ? <Alert type="info" content={`当前消息组：${currentGroup.subAccountName || ''}（${currentGroup.subAccountId}）`} />
        : item('subAccount', '消息组', true, <Select aria-label="消息组" placeholder="请选择消息组"
          value={values.subAccount} disabled={locked} onChange={value => update('subAccount', value)}
          options={groups.rows.map(row => ({ value: row.subAccountId,
            label: `${row.subAccountName || row.subAccountId} (${row.subAccountId})`, disabled: row.status === 2 }))} />)}
      {item('name', '模版名称', true, <Input aria-label="模版名称" placeholder="请输入" value={values.name}
        maxLength={50} showWordLimit disabled={locked} onChange={value => update('name', value)} />)}
      {item('channelType', '模版类型', true, <Select aria-label="模版类型" placeholder="请选择" value={values.channelType}
        options={overseasChannels} disabled={locked} onChange={value => update('channelType', value)} />)}
      {item('desc', '模版用途', false, <Input.TextArea aria-label="模版用途" placeholder="请输入" value={values.desc}
        maxLength={300} autoSize={{ minRows: 2, maxRows: 4 }} disabled={locked} onChange={value => update('desc', value)} />)}
      {item('content', '模版内容', true, <Input.TextArea aria-label="模版内容" placeholder="请输入短信模版内容" value={values.content}
        autoSize={{ minRows: 5, maxRows: 10 }} disabled={locked} onChange={value => update('content', value)} />)}
      {blank && <Alert type="warning" content="检测到开头或结尾处可能有空格、制表符、换行符，请检查后再提交。" />}
      <p className="intl-template-hint" aria-live="polite">当前 {estimate.characters} 字，本地预计 {estimate.segments} 条（仅固定正文，不含变量实际内容及签名，以实际发送计费为准）。</p>
      <p className="intl-template-hint">{'变量格式：${xxxx}，变量名称只支持英文、数字及下划线。'}</p>
    </div>
    <aside className="intl-template-preview" aria-label="短信预览">
      <h2>短信预览</h2><p className="intl-template-hint">具体以真实内容为准</p>
      <div className="intl-template-message" aria-live="polite">{values.content || '请输入内容'}</div>
      <div className="intl-template-notes">
        <p>短信字数含“模版内容＋变量内容＋签名”。</p>
        <p>GSM-7 编码短信单条最多 160 个编码单位，长短信按 153 个拆分；其他编码单条最多 70 个，长短信按 67 个拆分。</p>
      </div>
    </aside>
  </div>;
}
