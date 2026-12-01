import React from 'react';
import { afterEach, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { checkedOverseasTemplatePreview, OverseasTemplateForm, overseasTemplatePayload } from './overseas-template.jsx';
import { templateEstimate } from './overseas-template-fields.jsx';
import { SmsApp } from './app.jsx';
import { OperationError, SmsFormClient } from './client.js';

afterEach(() => { cleanup(); vi.restoreAllMocks(); });
const token = { expires_at: 2000000000, signature: 'b'.repeat(64) };
const draft = { subAccount: 'intl-grp', name: 'Login OTP', channelType: 'I18N_OTP', content: 'Your code is ${code}.', desc: 'App login verification' };
const group = { subAccountId: 'intl-grp', subAccountName: '海外消息组', status: 1 };
function preview(request, extra = {}) {
  return { area: 'overseas', request: { ...request, area: 'overseas' }, variables: ['code'], signatureRequired: false, confirmation: token, ...extra };
}
function client() {
  return { report: vi.fn().mockResolvedValue(), canOpenLinks: () => true, openLink: vi.fn().mockResolvedValue(),
    query: vi.fn(async () => ({ list: [group], total: 1 })),
    call: vi.fn(async (name, args) => {
      if (name === 'preview_overseas_template') return preview(args.request);
      if (name === 'submit_overseas_template') return { templateId: 'ST_intl_1', applyId: '2001', status: 1 };
      if (name === 'list_templates') return { list: [
        { templateId: 'ST_intl_1', id: '2001', status: 1, isOrder: true },
        { templateId: 'ST_intl_1', id: '1001', status: 3, isOrder: false },
      ], matchedCount: 2, totalKnown: false };
      throw new Error(`Unexpected tool ${name}`);
    }) };
}
async function ready() { await screen.findByText('当前消息组：海外消息组（intl-grp）'); }

it('对齐国际弹窗：上下文消息组只读、实时预览、取消确定，没有额外核对或勾选', async () => {
  const api = client(), user = userEvent.setup();
  render(<OverseasTemplateForm client={api} prefill={draft} />);
  await ready();
  expect(screen.queryByRole('combobox', { name: '消息组' })).toBeNull();
  expect(screen.queryByRole('checkbox')).toBeNull();
  expect(screen.queryByRole('button', { name: /核对|确认提交/ })).toBeNull();
  expect(screen.queryByText('关联签名')).toBeNull();
  expect(screen.queryByText('使用平台生成短链')).toBeNull();
  expect(screen.getByLabelText('短信预览').textContent).toContain(draft.content);
  expect(api.call).not.toHaveBeenCalled();
  expect(screen.queryByRole('link', { name: /官网计费说明|官方计费说明/ })).toBeNull();
  expect(api.openLink).not.toHaveBeenCalled();
  expect(screen.getByText(/GSM-7 编码短信/)).toBeTruthy();
  await user.click(screen.getByRole('button', { name: '确定' }));
  await screen.findByText('国际模板申请已提交');
  expect(screen.getByText('模板ID：ST_intl_1')).toBeTruthy();
  expect(screen.queryByText(/模板编号|申请单号/)).toBeNull();
  expect(screen.queryByText('2001', { exact: false })).toBeNull();
  expect(api.call.mock.calls.map(([name]) => name)).toEqual(['preview_overseas_template', 'submit_overseas_template']);
  expect(api.call.mock.calls[1]).toEqual(['submit_overseas_template', { request: { ...draft, area: 'overseas' }, confirmation: token }, { write: true, requireReceipt: true }]);
  expect(api.report).toHaveBeenCalledWith({ form: 'overseas_template', state: 'submitted', templateId: 'ST_intl_1', applyId: '2001', status: 1 });
  expect(screen.queryByRole('button', { name: '确定' })).toBeNull();
  await user.click(screen.getByRole('button', { name: '刷新审核状态' }));
  await screen.findByText(/本次申请单 审核中/);
  expect(screen.getByText(/正式模板 审核通过/)).toBeTruthy();
  expect(api.call.mock.calls[2]).toEqual(['list_templates', { area: 'overseas', sub_accounts: ['intl-grp'], template_id: 'ST_intl_1', custom_only: true }]);
});

it('正文修改即时更新预览，不发出模型或业务请求，保留首尾空白', async () => {
  const api = client(), user = userEvent.setup();
  const { container } = render(<OverseasTemplateForm client={api} prefill={draft} />);
  await ready();
  const content = '  Hello ${customer}\n';
  fireEvent.change(screen.getByRole('textbox', { name: '模版内容' }), { target: { value: content } });
  expect(container.querySelector('.intl-template-message').textContent).toBe(content);
  expect(screen.getByText(/检测到开头或结尾/)).toBeTruthy();
  expect(api.call).not.toHaveBeenCalled();
  await user.click(screen.getByRole('button', { name: '确定' }));
  await screen.findByText('国际模板申请已提交');
  expect(api.call.mock.calls[1][1].request.content).toBe(content);
});

it('未给消息组时提供候选，选择后直接提交，不额外固定用户选择', async () => {
  const api = client(), user = userEvent.setup();
  render(<OverseasTemplateForm client={api} prefill={{ ...draft, subAccount: undefined }} />);
  await waitFor(() => expect(api.query).toHaveBeenCalledTimes(1));
  await user.click(screen.getByRole('button', { name: '确定' }));
  await screen.findByText('请选择消息组。');
  expect(api.call).not.toHaveBeenCalled();
  await user.click(screen.getByRole('combobox', { name: '消息组' }));
  const option = await screen.findByText('海外消息组 (intl-grp)');
  expect(option.getAttribute('aria-disabled')).not.toBe('true');
  fireEvent.click(option);
  expect(screen.getByRole('combobox', { name: '消息组' })).toBeTruthy();
  await user.click(screen.getByRole('button', { name: '确定' }));
  await screen.findByText('国际模板申请已提交');
});

it('营销模板不展示或隐式提交短链预填，且不用国内营销退订规则', async () => {
  const api = client(), user = userEvent.setup();
  const prefill = { ...draft, channelType: 'I18N_MKT', content: 'Visit https://example.com/offer', shortUrlConfig: { isEnabled: '1', isNeedClickDetails: '1' } };
  render(<OverseasTemplateForm client={api} prefill={prefill} />); await ready();
  expect(screen.queryByText('个性化点击情况统计')).toBeNull();
  expect(screen.queryByText('使用平台生成短链')).toBeNull();
  await user.click(screen.getByRole('button', { name: '确定' }));
  await screen.findByText('国际模板申请已提交');
  expect(api.call.mock.calls[1][1].request).toEqual({ ...draft, content: prefill.content, channelType: 'I18N_MKT', area: 'overseas' });
});

it.each([
  [{ name: '' }, '请填写模版名称。'], [{ channelType: undefined }, '请选择国际模版类型。'],
  [{ content: '' }, '请填写模版内容。'], [{ content: '${volc_sms_url_token}' }, '不能使用变量名"volc_sms_url_token"，请修改变量名。'],
  [{ content: 'Code ${bad-var}' }, '请使用完整的 ${变量名}，名称仅含英文、数字或下划线。'],
])('本地填写错误 %s 在字段旁提示，不发请求', async (patch, message) => {
  const api = client(), user = userEvent.setup();
  render(<OverseasTemplateForm client={api} prefill={{ ...draft, ...patch }} />); await ready();
  await user.click(screen.getByRole('button', { name: '确定' }));
  await screen.findByText(message);
  expect(api.call).not.toHaveBeenCalled();
});

it('禁用消息组不固定显示且不能提交，即使已有预填', async () => {
  const api = client(), user = userEvent.setup();
  api.query.mockResolvedValue({ list: [{ ...group, status: 2 }], total: 1 });
  render(<OverseasTemplateForm client={api} prefill={draft} />);
  await waitFor(() => expect(api.query).toHaveBeenCalled());
  await user.click(screen.getByRole('button', { name: '确定' }));
  await screen.findByText('消息组已禁用，无法新增模版。');
  expect(api.call).not.toHaveBeenCalled();
});

it('预填组补查失败后可重试，核实后才只读展示', async () => {
  const api = client(), user = userEvent.setup();
  let extra = 0;
  api.query.mockImplementation(async (action, params) => {
    if (params.subAccount) {
      extra += 1;
      if (extra === 1) throw new OperationError('补查超时');
      return { list: [group], total: 1 };
    }
    return { list: [], total: 1 };
  });
  render(<OverseasTemplateForm client={api} prefill={draft} />);
  await screen.findByText('补查超时');
  await user.click(screen.getByRole('button', { name: '重新加载消息组' }));
  await ready(); expect(extra).toBe(2);
  expect(screen.queryByRole('combobox', { name: '消息组' })).toBeNull();
});

it('无效预填消息组允许改选，不伪造已核实上下文', async () => {
  const api = client(); api.query.mockResolvedValue({ list: [], total: 0 });
  render(<OverseasTemplateForm client={api} prefill={draft} />);
  await screen.findByText('预填消息组当前不可用，请重新选择。');
  expect(screen.getByRole('combobox', { name: '消息组' })).toBeTruthy();
});

it('取消不写入，迟到预检在卸载后不会提交', async () => {
  const api = client(), user = userEvent.setup();
  const page = render(<OverseasTemplateForm client={api} prefill={draft} />); await ready();
  await user.click(screen.getByRole('button', { name: '取消' }));
  await screen.findByText('已取消创建');
  expect(api.call).not.toHaveBeenCalled();
  expect(api.report).toHaveBeenCalledWith({ form: 'overseas_template', state: 'abandoned' });
  page.unmount();
  let resolve;
  const next = client(); next.call.mockImplementation(() => new Promise(done => { resolve = done; }));
  const second = render(<OverseasTemplateForm client={next} prefill={draft} />); await ready();
  await user.click(screen.getByRole('button', { name: '确定' }));
  second.unmount(); await act(async () => resolve(preview(draft)));
  expect(next.call).toHaveBeenCalledTimes(1);
});

it('双击确定只预检提交一次，期间不可修改或取消', async () => {
  const api = client(), user = userEvent.setup(); let resolve;
  const normal = api.call.getMockImplementation();
  api.call.mockImplementation((name, args) => name === 'submit_overseas_template' ? new Promise(done => { resolve = done; }) : normal(name, args));
  render(<OverseasTemplateForm client={api} prefill={draft} />); await ready();
  await user.dblClick(screen.getByRole('button', { name: '确定' }));
  expect(screen.getByRole('button', { name: '取消' }).disabled).toBe(true);
  expect(screen.getByRole('textbox', { name: '模版内容' }).disabled).toBe(true);
  expect(api.call).toHaveBeenCalledTimes(2);
  await act(async () => resolve({ templateId: 'ST_intl_1', status: 1 }));
  await screen.findByText('国际模板申请已提交');
});

it('预检网络失败可以直接重试确定，不误锁为未知写入', async () => {
  const api = client(), user = userEvent.setup(); api.call.mockRejectedValueOnce(new Error('预检连接中断'));
  render(<OverseasTemplateForm client={api} prefill={draft} />); await ready();
  await user.click(screen.getByRole('button', { name: '确定' })); await screen.findByText('预检连接中断');
  expect(screen.getByRole('button', { name: '确定' }).disabled).toBe(false);
  expect(screen.queryByRole('button', { name: '查询同名记录' })).toBeNull();
  await user.click(screen.getByRole('button', { name: '确定' })); await screen.findByText('国际模板申请已提交');
});

it('预检返回不同正文不自动写入', async () => {
  const api = client(), user = userEvent.setup(); api.call.mockResolvedValueOnce(preview({ ...draft, content: 'tampered' }));
  render(<OverseasTemplateForm client={api} prefill={draft} />); await ready();
  await user.click(screen.getByRole('button', { name: '确定' })); await screen.findByText(/核对结果与填写内容不一致/);
  expect(api.call).toHaveBeenCalledTimes(1);
});

it.each(['read-timeout', 'bridge-disconnect', 'missing-envelope', 'empty-error'])('写回执未确定时只允许查询，不重复提交 %s', async mode => {
  const api = client(), user = userEvent.setup(), normal = api.call.getMockImplementation();
  const dispatch = vi.fn(async () => {
    if (mode === 'bridge-disconnect') throw new Error('宿主连接中断');
    if (mode === 'missing-envelope') return { isError: true };
    if (mode === 'empty-error') return { isError: true, structuredContent: { success: false, error: {} } };
    return { isError: true, structuredContent: { success: false, action: 'ApplySmsTemplate', request_id: 'write-request',
      error: { code: 'ReadTimeout', source: 'transport', message: '响应读超时', outcome_unknown: true } } };
  });
  const bridge = new SmsFormClient({ callServerTool: dispatch });
  api.call.mockImplementation((name, ...args) => name === 'submit_overseas_template' ? bridge.call(name, ...args) : normal(name, ...args));
  render(<OverseasTemplateForm client={api} prefill={draft} />); await ready();
  await user.click(screen.getByRole('button', { name: '确定' })); await screen.findByText('申请结果待核实');
  expect(screen.getByRole('button', { name: '确定' }).disabled).toBe(true);
  expect(screen.getByRole('button', { name: '取消' }).disabled).toBe(true);
  api.call.mockResolvedValueOnce({ list: [], matchedCount: 0 });
  await user.click(screen.getByRole('button', { name: '查询同名记录' }));
  await screen.findByText(/暂未查到同名记录/);
  expect(api.call).toHaveBeenLastCalledWith('list_templates', { area: 'overseas', sub_accounts: ['intl-grp'], name: draft.name, channel_type: draft.channelType, exact_name: true });
  await user.click(screen.getByRole('button', { name: '确定' })); expect(dispatch).toHaveBeenCalledTimes(1);
});

it('明确拒绝保留输入，修改后点确定可重新提交', async () => {
  const api = client(), user = userEvent.setup(), normal = api.call.getMockImplementation(); let writes = 0;
  api.call.mockImplementation(async (name, args) => {
    if (name === 'submit_overseas_template' && ++writes === 1) throw new OperationError('模板名称需修改', { code: 1007 });
    return normal(name, args);
  });
  render(<OverseasTemplateForm client={api} prefill={draft} />); await ready();
  await user.click(screen.getByRole('button', { name: '确定' })); await screen.findByText('模板名称需修改');
  await user.clear(screen.getByRole('textbox', { name: '模版名称' })); await user.type(screen.getByRole('textbox', { name: '模版名称' }), 'New name');
  await user.click(screen.getByRole('button', { name: '确定' })); await screen.findByText('国际模板申请已提交');
});

it('仅有申请单号时隐藏编号，但保留内部回执且不虚构模板ID', async () => {
  const api = client(), user = userEvent.setup(), normal = api.call.getMockImplementation();
  api.call.mockImplementation((name, args) => name === 'submit_overseas_template' ? { applyId: '9007199254740993', status: 1 } : normal(name, args));
  render(<OverseasTemplateForm client={api} prefill={draft} />); await ready();
  await user.click(screen.getByRole('button', { name: '确定' })); await screen.findByText('国际模板申请已提交');
  expect(screen.queryByText(/申请单号|9007199254740993|模板ID/)).toBeNull();
  expect(api.report).toHaveBeenCalledWith({ form: 'overseas_template', state: 'submitted', applyId: '9007199254740993', status: 1 });
  expect(screen.queryByRole('button', { name: '刷新审核状态' })).toBeNull();
});

it('宿主不允许原生表单提交时，输入框 Enter 提交、正文 Enter 只换行', async () => {
  const api = client(); render(<OverseasTemplateForm client={api} prefill={draft} />); await ready();
  fireEvent.keyDown(screen.getByRole('textbox', { name: '模版内容' }), { key: 'Enter' });
  expect(api.call).not.toHaveBeenCalled();
  fireEvent.keyDown(screen.getByRole('textbox', { name: '模版名称' }), { key: 'Enter' });
  await screen.findByText('国际模板申请已提交');
});

it('SmsApp 路由国际模板页面', async () => {
  render(<SmsApp client={client()} ready supported toolResult={{ structuredContent: { form: 'overseas_template', mode: 'input' }, _meta: { 'sms/form': { prefill: draft } } }} />);
  await screen.findByRole('heading', { name: '创建国际/港澳台短信模板' });
});

it('payload 保留名称长度契约、拒绝非法变量，不引入国内变量数量限制', () => {
  expect(() => overseasTemplatePayload({ ...draft, name: '中'.repeat(34) })).toThrow('100 个字节');
  expect(() => overseasTemplatePayload({ ...draft, content: '${bad-var}' })).toThrow(OperationError);
  expect(() => overseasTemplatePayload({ ...draft, content: '${volc_sms_url_token}' })).toThrow('volc_sms_url_token');
  expect(overseasTemplatePayload({ ...draft, content: 'Welcome', desc: '' })).not.toHaveProperty('desc');
  expect(overseasTemplatePayload({ ...draft, content: '${first}${second}' }).content).toBe('${first}${second}');
  expect(() => checkedOverseasTemplatePreview(preview(draft), { ...draft, area: 'overseas', content: 'different' })).toThrow(OperationError);
});

it.each([
  ['a'.repeat(160), 1], ['a'.repeat(161), 2], ['你'.repeat(70), 1], ['你'.repeat(71), 2],
  ['^'.repeat(81), 2], ['${code}', 0], ['', 0], ['😊'.repeat(36), 2],
])('本地预计条数明确区分 GSM7 和 Unicode：%s', (content, segments) => {
  expect(templateEstimate(content)).toEqual({ characters: content.length, segments });
});


it('表单控件使用垂直标签，不依赖原生 form submit', async () => {
  const { container } = render(<OverseasTemplateForm client={client()} prefill={draft} />); await ready();
  expect(container.querySelector('form')).toBeNull();
  expect(container.querySelectorAll('.arco-form-layout-vertical')).toHaveLength(4);
  expect(screen.getByRole('button', { name: '确定' }).type).toBe('button');
});
