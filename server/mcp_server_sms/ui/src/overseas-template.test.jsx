import React from 'react';
import { afterEach, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {
  checkedOverseasTemplatePreview,
  OverseasTemplateForm,
  overseasTemplatePayload,
} from './overseas-template.jsx';
import { SmsApp } from './app.jsx';
import { OperationError, SmsFormClient } from './client.js';

afterEach(cleanup);

const token = { expires_at: 2000000000, signature: 'b'.repeat(64) };
const draft = {
  subAccount: 'intl-grp',
  name: 'Login OTP',
  channelType: 'I18N_OTP',
  content: 'Your code is ${code}.',
  desc: 'App login verification',
};

function preview(request, extra = {}) {
  return {
    area: 'overseas',
    request: { ...request, area: 'overseas' },
    variables: ['code'],
    signatureRequired: false,
    confirmation: token,
    ...extra,
  };
}

function client() {
  return {
    report: vi.fn().mockResolvedValue(),
    canOpenLinks: () => true,
    openLink: vi.fn().mockResolvedValue(),
    query: vi.fn(async action => {
      if (action === 'GetSubAccountListForAgent') {
        return { list: [{ subAccountId: 'intl-grp', subAccountName: '海外消息组' }], total: 1 };
      }
      return { list: [], total: 0 };
    }),
    call: vi.fn(async (name, args) => {
      if (name === 'list_templates') return {
        list: [
          { templateId: 'ST_intl_1', id: '2001', status: 1, isOrder: true },
          { templateId: 'ST_intl_1', id: '1001', status: 3, isOrder: false },
          ...Array.from({ length: 18 }, (_, i) => ({ templateId: 'ST_intl_1', id: String(50 + i), status: 2, isOrder: true })),
        ],
        matchedCount: 21, totalKnown: false,
      };
      if (name === 'preview_overseas_template') return preview(args.request);
      if (name === 'submit_overseas_template') return { templateId: 'ST_intl_1', applyId: '2001', status: 1 };
      throw new Error(`Unexpected tool ${name}`);
    }),
  };
}

it('国际模板表单不含签名控件，完整走通预填、核对预览、提交与状态刷新', async () => {
  const api = client();
  const user = userEvent.setup();
  render(<OverseasTemplateForm client={api} prefill={draft} />);
  await waitFor(() => expect(api.query).toHaveBeenCalledWith('GetSubAccountListForAgent', { pageIndex: 1, pageSize: 100 }));
  await waitFor(() => expect(screen.getByRole('button', { name: '核对国际模板申请' }).disabled).toBe(false));
  expect(screen.queryByLabelText('关联签名')).toBeNull();
  await user.click(screen.getByRole('button', { name: '官网计费说明' }));
  expect(api.openLink).toHaveBeenCalledWith(expect.stringContaining('/international-and-hong-kong-macao-and-taiwan-sms'));
  expect(api.call).not.toHaveBeenCalled();

  await user.click(screen.getByRole('button', { name: '核对国际模板申请' }));
  await screen.findByRole('button', { name: '确认提交国际模板' });
  expect(screen.getByText('无需签名')).toBeTruthy();
  expect(api.call).toHaveBeenCalledWith('preview_overseas_template', {
    request: { ...draft, area: 'overseas' },
  });

  await user.click(screen.getByText('我已核对以上信息，同意提交本次操作'));
  await user.click(screen.getByRole('button', { name: '确认提交国际模板' }));
  await screen.findByText('国际模板申请已受理');
  expect(api.call).toHaveBeenCalledWith(
    'submit_overseas_template',
    { request: { ...draft, area: 'overseas' }, confirmation: token },
    { write: true, requireReceipt: true },
  );
  expect(api.report).toHaveBeenCalledWith({
    form: 'overseas_template', state: 'submitted', templateId: 'ST_intl_1', applyId: '2001', status: 1,
  });

  await user.click(screen.getByRole('button', { name: '刷新审核状态' }));
  await screen.findByText(/本次匹配 21 条，展示 20 条。本次申请单 审核中，正式模板 审核通过/);
  expect(api.call).toHaveBeenCalledWith('list_templates', {
    sub_accounts: ['intl-grp'], area: 'overseas', template_id: 'ST_intl_1', custom_only: true,
  });
});

it('拒绝缺失消息组、非国际类型、非法占位符与 OTP 短链配置', () => {
  expect(() => overseasTemplatePayload({ ...draft, subAccount: '' })).toThrow('请选择消息组');
  expect(() => overseasTemplatePayload({ ...draft, channelType: 'CN_OTP' })).toThrow('请选择国际模版类型');
  expect(() => overseasTemplatePayload({ ...draft, content: 'Code ${bad-var}' })).toThrow(OperationError);
  expect(() => overseasTemplatePayload({ ...draft, shortUrlConfig: { isEnabled: '1' } })).toThrow('I18N_MKT');
  expect(() => checkedOverseasTemplatePreview(preview(draft, { request: { ...draft, area: 'overseas', content: 'tampered' } }), { ...draft, area: 'overseas' })).toThrow(OperationError);
});

it('SmsApp 正确路由 overseas_template 表单并透传预填数据', async () => {
  const api = client();
  render(<SmsApp
    client={api}
    ready
    supported
    toolResult={{
      structuredContent: { form: 'overseas_template', mode: 'input' },
      _meta: { 'sms/form': { prefill: draft } },
    }}
  />);
  await screen.findByRole('heading', { name: '申请国际/港澳台短信模板' });
  expect(screen.getByLabelText('模版名称').value).toBe('Login OTP');
});

it.each(['read-timeout', 'bridge-disconnect', 'missing-envelope', 'empty-error'])('提交回执无法确认时锁定写入并允许只读核对 %s', async mode => {
  const api = client();
  const user = userEvent.setup();
  const normal = api.call.getMockImplementation();
  const dispatch = vi.fn(async () => {
    if (mode === 'bridge-disconnect') throw new Error('宿主连接中断');
    if (mode === 'missing-envelope') return { isError: true };
    if (mode === 'empty-error') return { isError: true, structuredContent: { success: false, error: {} } };
    return { isError: true, structuredContent: { success: false, action: 'ApplySmsTemplate', request_id: 'write-request', error: {
      code: 'ReadTimeout', source: 'transport', message: '响应读超时', outcome_unknown: true,
    } } };
  });
  const bridge = new SmsFormClient({ callServerTool: dispatch });
  const check = vi.fn().mockResolvedValueOnce({ list: [], matchedCount: 0 }).mockResolvedValue({
    list: [{ name: draft.name, channelType: draft.channelType, isOrder: true, status: 1, id: '55' }], matchedCount: 1,
  });
  api.call.mockImplementation((name, ...args) => {
    if (name === 'submit_overseas_template') return bridge.call(name, ...args);
    if (name === 'list_templates') return check(...args);
    return normal(name, ...args);
  });
  render(<OverseasTemplateForm client={api} prefill={draft} />);
  await user.click(await screen.findByRole('button', { name: '核对国际模板申请' }));
  const submit = await screen.findByRole('button', { name: '确认提交国际模板' });
  await user.click(screen.getByText('我已核对以上信息，同意提交本次操作'));
  await user.click(submit);
  await screen.findByText('申请结果待核实');
  expect(submit.disabled).toBe(true);
  expect(screen.getByRole('button', { name: '返回修改' }).disabled).toBe(true);
  expect(check).not.toHaveBeenCalled();
  const lookup = screen.getByRole('button', { name: '查询同名记录' });
  await user.click(lookup);
  expect(check).toHaveBeenCalledWith({ area: 'overseas', sub_accounts: [draft.subAccount], name: draft.name, channel_type: draft.channelType, exact_name: true });
  expect(await screen.findByText(/暂未查到同名记录/)).toBeTruthy();
  await user.click(lookup);
  expect(await screen.findByText(/55 · 申请单 审核中/)).toBeTruthy();
  if (mode === 'read-timeout') {
    expect(screen.getByText('响应读超时')).toBeTruthy();
    expect(screen.getByText('错误码：ReadTimeout')).toBeTruthy();
    expect(screen.getByText('排障编号：write-request')).toBeTruthy();
  }
  await user.click(submit);
  expect(submit.disabled).toBe(true);
  expect(dispatch).toHaveBeenCalledTimes(1);
});

it.each([['0', false, '关闭'], ['1', false, '开启'], ['0', true, '开启']])(
  '营销短链确认展示已选的个性化点击情况统计 %s %s', async (initial, change, label) => {
    const api = client();
    const user = userEvent.setup();
    const prefill = { ...draft, channelType: 'I18N_MKT', content: 'https://example.com/offer',
      shortUrlConfig: { isEnabled: '1', isNeedClickDetails: initial } };
    render(<OverseasTemplateForm client={api} prefill={prefill} />);
    if (change) await user.click(within(screen.getByLabelText('个性化点击情况统计')).getByText('是'));
    await user.click(await screen.findByRole('button', { name: '核对国际模板申请' }));
    await screen.findByRole('button', { name: '确认提交国际模板' });
    expect(screen.getByText('个性化点击情况统计', { selector: 'dt' }).nextElementSibling.textContent).toBe(label);
  },
);

it('明确拒绝后仍可修改并重新核对', async () => {
  const api = client();
  const normal = api.call.getMockImplementation();
  const user = userEvent.setup();
  const bridge = new SmsFormClient({ callServerTool: vi.fn().mockResolvedValue({ isError: true, structuredContent: {
    success: false, action: 'ApplySmsTemplate', request_id: 'refusal', error: { code: 1007, message: '模板名称需修改', outcome_unknown: false },
  } }) });
  api.call.mockImplementation((name, ...args) => name === 'submit_overseas_template' ? bridge.call(name, ...args) : normal(name, ...args));
  render(<OverseasTemplateForm client={api} prefill={draft} />);
  await user.click(await screen.findByRole('button', { name: '核对国际模板申请' }));
  const submit = await screen.findByRole('button', { name: '确认提交国际模板' });
  await user.click(screen.getByText('我已核对以上信息，同意提交本次操作'));
  await user.click(submit);
  expect(await screen.findByText('模板名称需修改')).toBeTruthy();
  expect(screen.getByRole('button', { name: '核对国际模板申请' }).disabled).toBe(false);
  expect(screen.queryByRole('button', { name: '查询同名记录' })).toBeNull();
});

it('仅有申请单号时展示原回执', async () => {
  const applyId = '9007199254740993';
  const api = client();
  api.call.mockImplementation(async (name, args) => {
    if (name === 'preview_overseas_template') return preview(args.request);
    if (name === 'submit_overseas_template') return { applyId, templateId: '', status: 1 };
    throw new Error(`Unexpected tool ${name}`);
  });
  const user = userEvent.setup();
  render(<OverseasTemplateForm client={api} prefill={draft} />);
  await waitFor(() => expect(screen.getByRole('button', { name: '核对国际模板申请' }).disabled).toBe(false));
  await user.click(screen.getByRole('button', { name: '核对国际模板申请' }));
  await screen.findByRole('button', { name: '确认提交国际模板' });
  await user.click(screen.getByText('我已核对以上信息，同意提交本次操作'));
  await user.click(screen.getByRole('button', { name: '确认提交国际模板' }));

  await screen.findByText('国际模板申请已受理');
  expect(screen.getByText(new RegExp('申请单号：' + applyId))).toBeTruthy();
  expect(screen.queryByRole('button', { name: '刷新审核状态' })).toBeNull();
  expect(api.call.mock.calls.some(([name]) => name === 'list_templates')).toBe(false);
  expect(api.report).toHaveBeenCalledWith({
    form: 'overseas_template', state: 'submitted', applyId, status: 1,
  });
});

it('消息组首屏加载失败后支持点击重试加载', async () => {
  const api = client();
  api.query
    .mockRejectedValueOnce(new OperationError('网络波动'))
    .mockResolvedValueOnce({ list: [{ subAccountId: 'intl-grp', subAccountName: '海外消息组' }], total: 1 });
  const user = userEvent.setup();
  render(<OverseasTemplateForm client={api} prefill={draft} />);
  await screen.findByText('网络波动');
  await user.click(screen.getByRole('button', { name: '重新加载消息组' }));
  await waitFor(() => expect(screen.queryByRole('button', { name: '重新加载消息组' })).toBeNull());
  expect(api.query).toHaveBeenCalledTimes(2);
});

it('消息组首屏加载失败后，点击核对清空共用错误仍保留重试入口直到加载成功', async () => {
  const api = client();
  api.query
    .mockRejectedValueOnce(new OperationError('网络波动'))
    .mockResolvedValueOnce({ list: [{ subAccountId: 'intl-grp', subAccountName: '海外消息组' }], total: 1 });
  const user = userEvent.setup();
  render(<OverseasTemplateForm client={api} prefill={{ ...draft, subAccount: undefined }} />);
  await screen.findByText('网络波动');
  expect(screen.getByRole('button', { name: '重新加载消息组' })).toBeTruthy();

  await user.click(screen.getByRole('button', { name: '核对国际模板申请' }));
  await screen.findByText('请选择消息组。');
  expect(screen.queryByText('网络波动')).toBeNull();
  expect(screen.getByRole('button', { name: '重新加载消息组' })).toBeTruthy();

  await user.click(screen.getByRole('button', { name: '重新加载消息组' }));
  await waitFor(() => expect(screen.queryByRole('button', { name: '重新加载消息组' })).toBeNull());
  expect(api.query).toHaveBeenCalledTimes(2);
});

it('预填消息组不在首页且补查失败后，点击重试会再次补查并回显组名', async () => {
  const api = client();
  let extraLookups = 0;
  api.query.mockImplementation(async (action, params) => {
    if (action !== 'GetSubAccountListForAgent') return { list: [], total: 0 };
    if (params.subAccount === 'intl-extra') {
      extraLookups += 1;
      if (extraLookups === 1) throw new OperationError('补查超时');
      return { list: [{ subAccountId: 'intl-extra', subAccountName: '二页海外消息组' }], total: 1 };
    }
    return { list: [{ subAccountId: 'intl-other', subAccountName: '首页消息组' }], total: 101 };
  });
  const user = userEvent.setup();
  render(<OverseasTemplateForm client={api} prefill={{ ...draft, subAccount: 'intl-extra' }} />);
  await screen.findByText('补查超时');
  expect(screen.getByRole('button', { name: '重新加载消息组' })).toBeTruthy();
  expect(extraLookups).toBe(1);

  await user.click(screen.getByRole('button', { name: '重新加载消息组' }));
  await waitFor(() => expect(screen.queryByRole('button', { name: '重新加载消息组' })).toBeNull());
  expect(extraLookups).toBe(2);
  expect(await screen.findByText('二页海外消息组 (intl-extra)')).toBeTruthy();
});

it('关闭营销短链时重置个性化点击情况统计，保证预览与提交一致', async () => {
  const api = client();
  const user = userEvent.setup();
  const prefill = {
    ...draft,
    channelType: 'I18N_MKT',
    content: 'https://example.com/offer',
    shortUrlConfig: { isEnabled: '1', isNeedClickDetails: '1' },
  };
  render(<OverseasTemplateForm client={api} prefill={prefill} />);
  await waitFor(() => expect(screen.getByRole('button', { name: '核对国际模板申请' }).disabled).toBe(false));
  await user.click(within(screen.getByLabelText('使用平台生成短链')).getByText('否'));
  await user.click(screen.getByRole('button', { name: '核对国际模板申请' }));
  await screen.findByRole('button', { name: '确认提交国际模板' });
  expect(api.call).toHaveBeenCalledWith('preview_overseas_template', {
    request: {
      ...prefill,
      area: 'overseas',
      shortUrlConfig: { isEnabled: '0', isNeedClickDetails: '0' },
    },
  });
});
