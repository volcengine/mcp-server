import React from 'react';
import { act, cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, it, vi } from 'vitest';
import { AllServiceForm } from './all-service.jsx';
import { SmsApp } from './app.jsx';
import { OperationError } from './client.js';

afterEach(() => { cleanup(); vi.restoreAllMocks(); });
const products = ['sms', 'sms_intl'];
const protocols = [68938, 67343, 67416, 66708, 136520].map(id => ({ id, title: `协议${id}`, url: `https://example.com/${id}` }));
const options = [
  { products: ['sms'], protocols: protocols.slice(0, 4), confirmation: 'domestic-token' },
  { products: ['sms_intl'], protocols: [...protocols.slice(0, 3), protocols[4]], confirmation: 'intl-token' },
  { products, protocols, confirmation: 'token' },
];
const listing = {
  product: 'all', status: 'selection_required', products: [], protocols: [], businessName: '示例主体',
  consoleUrl: 'https://example.com/console', selectionOptions: options,
  items: products.map((product, i) => ({ product, status: 'activation_required', protocols: [],
    pricingUrl: `https://example.com/pricing${i}` })),
};
const completed = { ...listing, selectionOptions: [], products, status: 'available', requestId: 'request',
  items: listing.items.map(row => ({ ...row, status: 'available' })) };
function client(...responses) {
  return { call: vi.fn().mockImplementation(() => {
    const response = responses.shift();
    return response instanceof Error ? Promise.reject(response) : Promise.resolve(response);
  }), report: vi.fn().mockResolvedValue(), canOpenLinks: () => false };
}
async function selectBoth(user) {
  await user.click(await screen.findByRole('checkbox', { name: '选择国内短信' }));
  await user.click(screen.getByRole('checkbox', { name: '选择国际/港澳台短信' }));
}
async function agreeAndSubmit(user) {
  await user.click(screen.getByRole('checkbox', { name: '我已阅读并同意以上协议，并确认办理所选短信商品。' }));
  await user.click(screen.getByRole('button', { name: '同意协议并开通' }));
}

it('进入即展示公共协议，不默认全选，也没有额外核对按钮', async () => {
  const api = client(listing);
  render(<AllServiceForm client={api} />);
  const checkbox = await screen.findByRole('checkbox', { name: '选择国内短信' });
  expect(checkbox.checked).toBe(false);
  expect(screen.getByRole('checkbox', { name: '选择国际/港澳台短信' }).checked).toBe(false);
  expect(screen.queryByText(/状态：|等待开通/)).toBeNull();
  expect(screen.getByRole('button', { name: '同意协议并开通' }).disabled).toBe(true);
  expect(screen.queryByRole('button', { name: /核对/ })).toBeNull();
  expect(screen.getByRole('list').querySelectorAll('li')).toHaveLength(3);
  expect(api.call.mock.calls).toEqual([['get_sms_service_onboarding', { product: 'all' }]]);
});

it('选择后直接展示去重协议，无额外请求，勾选同意后才提交', async () => {
  const user = userEvent.setup();
  const api = client(listing, completed);
  render(<AllServiceForm client={api} />);
  await selectBoth(user);
  expect(screen.getByRole('list').querySelectorAll('li')).toHaveLength(5);
  expect(screen.getByRole('link', { name: '协议136520' }).href).toBe('https://example.com/136520');
  expect(api.call).toHaveBeenCalledTimes(1);
  expect(screen.getByRole('button', { name: '同意协议并开通' }).disabled).toBe(true);
  await agreeAndSubmit(user);
  await screen.findByText('短信服务开通成功');
  expect(api.call.mock.calls[1]).toEqual(['submit_sms_service_onboarding', { product: 'all', products, confirmation: 'token' }, { write: true, requireReceipt: true }]);
  expect(api.report).toHaveBeenCalledWith({ form: 'service', product: 'all', products, state: 'available', requestId: 'request',
    results: products.map(product => ({ product, state: 'available' })) });
});

it('切换选择即时更新协议并清除同意，只提交该选择的票据', async () => {
  const user = userEvent.setup();
  const api = client(listing, { ...completed, products: ['sms'] });
  render(<AllServiceForm client={api} />);
  await selectBoth(user);
  await user.click(screen.getByRole('checkbox', { name: '我已阅读并同意以上协议，并确认办理所选短信商品。' }));
  await user.click(screen.getByRole('checkbox', { name: '选择国际/港澳台短信' }));
  expect(screen.getByRole('list').querySelectorAll('li')).toHaveLength(4);
  expect(screen.queryByRole('link', { name: '协议136520' })).toBeNull();
  expect(screen.getByRole('checkbox', { name: '我已阅读并同意以上协议，并确认办理所选短信商品。' }).checked).toBe(false);
  expect(api.call).toHaveBeenCalledTimes(1);
  await agreeAndSubmit(user);
  expect(api.call.mock.calls[1][1]).toEqual({ product: 'all', products: ['sms'], confirmation: 'domestic-token' });
});

it('国际单选只展示国际 SLA，不引入国内商品或国内 SLA', async () => {
  const user = userEvent.setup();
  const api = client(listing, { ...completed, products: ['sms_intl'] });
  render(<AllServiceForm client={api} />);
  await user.click(await screen.findByRole('checkbox', { name: '选择国际/港澳台短信' }));
  expect(screen.getByRole('list').querySelectorAll('li')).toHaveLength(4);
  expect(screen.queryByRole('link', { name: '协议66708' })).toBeNull();
  await agreeAndSubmit(user);
  expect(api.call.mock.calls[1][1]).toEqual({ product: 'all', products: ['sms_intl'], confirmation: 'intl-token' });
});

it('已开通、欠费、关停商品不能选择或提交', async () => {
  const api = client({ ...listing, items: listing.items.map((row, i) => ({ ...row, status: i ? 'arrears_closed' : 'available' })) });
  render(<AllServiceForm client={api} />);
  expect((await screen.findByRole('checkbox', { name: '选择国内短信' })).disabled).toBe(true);
  expect(screen.getByRole('checkbox', { name: '选择国际/港澳台短信' }).disabled).toBe(true);
  expect(screen.getByRole('button', { name: '同意协议并开通' }).disabled).toBe(true);
});

it('刷新撤销选择和同意，仍直接显示协议而非另加核对步骤', async () => {
  const user = userEvent.setup();
  const api = client(listing, listing);
  render(<AllServiceForm client={api} />);
  await selectBoth(user);
  await user.click(screen.getByRole('button', { name: '刷新服务状态' }));
  await waitFor(() => expect(screen.getByRole('checkbox', { name: '选择国内短信' }).checked).toBe(false));
  expect(screen.getByRole('list').querySelectorAll('li')).toHaveLength(3);
  expect(screen.queryByRole('button', { name: /核对/ })).toBeNull();
});

it('部分开通结果按商品显示，旧状态回查不解锁未知商品', async () => {
  const user = userEvent.setup();
  const result = { ...completed, status: 'submission_outcome_unknown', items: [completed.items[0],
    { ...listing.items[1], status: 'submission_outcome_unknown', orderDetail: '订单待核对', requestId: 'intl-request' }] };
  const api = client(listing, result, listing, completed);
  render(<AllServiceForm client={api} />);
  await selectBoth(user); await agreeAndSubmit(user);
  await screen.findByText('订单说明：订单待核对');
  await user.click(screen.getByRole('button', { name: '刷新服务状态' }));
  await waitFor(() => expect(api.call).toHaveBeenCalledTimes(3));
  expect(screen.getByRole('checkbox', { name: '选择国际/港澳台短信' }).disabled).toBe(true);
  expect(screen.getByRole('button', { name: '取消' }).disabled).toBe(true);
  await user.click(screen.getByRole('button', { name: '刷新服务状态' }));
  await screen.findByText('短信服务开通成功');
  expect(screen.queryByRole('button', { name: '刷新服务状态' })).toBeNull();
  expect(screen.queryByRole('checkbox')).toBeNull();
  expect(api.call.mock.calls.filter(([name]) => name === 'submit_sms_service_onboarding')).toHaveLength(1);
});

it.each([
  { unknown: true }, { source: 'transport', code: 'ReadTimeout' }, { code: 'invalid_response' },
])('未知写结果 %s 立即保护所选商品，不自动重试', async error => {
  const user = userEvent.setup();
  const api = client(listing, new OperationError('原始错误', error), listing);
  render(<AllServiceForm client={api} />);
  await selectBoth(user); await agreeAndSubmit(user);
  await screen.findByText('原始错误');
  expect(screen.getByRole('button', { name: '取消' }).disabled).toBe(true);
  await user.click(screen.getByRole('button', { name: '刷新服务状态' }));
  await waitFor(() => expect(api.call).toHaveBeenCalledTimes(3));
  expect(screen.getByRole('checkbox', { name: '选择国内短信' }).disabled).toBe(true);
});

it('提交双击只执行一次，期间禁止选择、刷新和取消', async () => {
  const user = userEvent.setup();
  let resolve;
  const api = client(listing);
  api.call.mockImplementationOnce(() => Promise.resolve(listing))
    .mockImplementationOnce(() => new Promise(done => { resolve = done; }));
  render(<AllServiceForm client={api} />);
  await selectBoth(user);
  await user.click(screen.getByRole('checkbox', { name: '我已阅读并同意以上协议，并确认办理所选短信商品。' }));
  await user.dblClick(screen.getByRole('button', { name: '同意协议并开通' }));
  expect(screen.getByRole('checkbox', { name: '选择国内短信' }).disabled).toBe(true);
  expect(screen.getByRole('button', { name: '刷新服务状态' }).disabled).toBe(true);
  expect(api.call).toHaveBeenCalledTimes(2);
  await act(async () => resolve(completed));
});

it('取消只结束页面，切换到国际页面会重置状态', async () => {
  const user = userEvent.setup();
  const api = client(listing, { status: 'activation_required', confirmation: 'intl-token', protocols,
    consoleUrl: listing.consoleUrl, pricingUrl: listing.items[1].pricingUrl });
  const toolResult = product => ({ structuredContent: { form: 'service', mode: 'input' }, _meta: { 'sms/form': { prefill: { product } } } });
  const { rerender } = render(<SmsApp ready supported client={api} toolResult={toolResult('all')} />);
  await screen.findByRole('checkbox', { name: '选择国内短信' });
  await user.click(screen.getByRole('button', { name: '取消' }));
  await screen.findByText('已取消开通');
  expect(api.report).toHaveBeenCalledWith({ form: 'service', product: 'all', state: 'abandoned' });
  rerender(<SmsApp ready supported client={api} toolResult={toolResult('sms_intl')} />);
  await screen.findByRole('heading', { name: '开通国际/港澳台短信服务' });
  expect(api.call.mock.calls).toEqual([['get_sms_service_onboarding', { product: 'all' }], ['get_sms_service_onboarding', { product: 'sms_intl' }]]);
});

it('确认成功后不提供刷新或重新提交，不追加状态请求', async () => {
  const user = userEvent.setup();
  const api = client(listing, completed);
  render(<AllServiceForm client={api} />);
  await selectBoth(user); await agreeAndSubmit(user);
  await screen.findByText('短信服务开通成功');
  expect(screen.queryByRole('button', { name: '刷新服务状态' })).toBeNull();
  expect(screen.queryByRole('checkbox')).toBeNull();
  expect(screen.queryByRole('button', { name: '同意协议并开通' })).toBeNull();
  expect(api.call).toHaveBeenCalledTimes(2);
});

it('部分协议失败后刷新并重新同意即可，无需额外核对', async () => {
  const user = userEvent.setup();
  const result = { ...listing, selectionOptions: [], products, status: 'protocol_confirmation_failed', failedDocuments: [136520], requestId: 'failed' };
  const fresh = { ...listing, selectionOptions: options.map(option => ({ ...option, confirmation: 'fresh-token' })) };
  const api = client(listing, result, fresh, completed);
  render(<AllServiceForm client={api} />);
  await selectBoth(user); await agreeAndSubmit(user);
  await screen.findByText(/部分协议签署失败，未发起商品开通/);
  expect(screen.getByRole('button', { name: '同意协议并开通' }).disabled).toBe(true);
  await user.click(screen.getByRole('button', { name: '刷新服务状态' }));
  await selectBoth(user); await agreeAndSubmit(user);
  expect(api.call.mock.calls[3][1].confirmation).toBe('fresh-token');
});


it('商品卡片不展示协议或计费入口，所有签署链接都在下方服务协议区', async () => {
  const user = userEvent.setup();
  const api = client(listing);
  const { container } = render(<AllServiceForm client={api} />);
  await selectBoth(user);
  const cards = container.querySelectorAll('.service-product-choice');
  expect(cards).toHaveLength(2);
  for (const card of cards) expect(card.querySelector('a')).toBeNull();
  const agreementSection = container.querySelector('.service-content');
  expect(agreementSection.querySelectorAll('.service-protocols a')).toHaveLength(5);
  expect(screen.queryByRole('link', { name: /计费/ })).toBeNull();
  expect(screen.queryByText(/短信计费结算规则/)).toBeNull();
  expect(container.querySelector('.service-panel').lastElementChild).toBe(agreementSection);
  expect(screen.getByText('支持向国际及中国港澳台地区发送短信验证码、短信通知、短信推广消息，服务范围覆盖230+国家/地区。')).toBeTruthy();
});


it('开通成功改为结果页，不保留禁用商品框、协议、同意框或开通按钮', async () => {
  const user = userEvent.setup();
  const api = client(listing, completed);
  const { container } = render(<AllServiceForm client={api} />);
  await selectBoth(user); await agreeAndSubmit(user);
  await screen.findByText('短信服务开通成功');
  expect(screen.getByText('国内短信、国际/港澳台短信已开通，相关协议已生效。')).toBeTruthy();
  expect(screen.queryByRole('checkbox')).toBeNull();
  expect(screen.queryByText('服务协议')).toBeNull();
  expect(container.querySelector('.service-product-choice')).toBeNull();
  expect(screen.queryByRole('button', { name: '同意协议并开通' })).toBeNull();
  expect(screen.getByText('本次请求编号：request')).toBeTruthy();
  expect(screen.queryByRole('button', { name: '刷新服务状态' })).toBeNull();
  expect(screen.getByRole('link', { name: '打开短信控制台' })).toBeTruthy();
  expect(api.call).toHaveBeenCalledTimes(2);
  expect(api.call.mock.calls.filter(([name]) => name === 'submit_sms_service_onboarding')).toHaveLength(1);
});

it('单选成功只报告本次所选商品，不误称另一商品也已开通', async () => {
  const user = userEvent.setup();
  const result = { ...completed, products: ['sms_intl'], items: [listing.items[0], completed.items[1]] };
  const api = client(listing, result);
  render(<AllServiceForm client={api} />);
  await user.click(await screen.findByRole('checkbox', { name: '选择国际/港澳台短信' }));
  await agreeAndSubmit(user);
  await screen.findByText('短信服务开通成功');
  expect(screen.getByText('国际/港澳台短信已开通，相关协议已生效。')).toBeTruthy();
  expect(screen.queryByText(/国内短信.*已开通/)).toBeNull();
  expect(screen.queryByRole('checkbox')).toBeNull();
});

it('打开时两商品已开通仅展示结果，不生成可再次提交的表单', async () => {
  const api = client(completed);
  render(<AllServiceForm client={api} />);
  await screen.findByText('短信服务已开通');
  expect(screen.queryByRole('button', { name: '刷新服务状态' })).toBeNull();
  expect(screen.queryByRole('checkbox')).toBeNull();
  expect(screen.queryByText('服务协议')).toBeNull();
  expect(api.call).toHaveBeenCalledTimes(1);
});

it('待生效仍可刷新，查询失败保留原始错误且不重复开通', async () => {
  const user = userEvent.setup();
  const pending = { ...completed, status: 'activation_pending', items: completed.items.map(row => ({ ...row, status: 'activation_pending' })) };
  const api = client(listing, pending, new OperationError('原始查询失败', { requestId: 'read-request' }));
  render(<AllServiceForm client={api} />);
  await selectBoth(user); await agreeAndSubmit(user);
  await screen.findByText('所选商品办理尚未全部完成，请按每个商品的状态核对。刷新不会重复提交。');
  await user.click(screen.getByRole('button', { name: '刷新服务状态' }));
  await screen.findByText('原始查询失败');
  expect(screen.queryByText('短信服务开通成功')).toBeNull();
  expect(screen.getByRole('button', { name: '刷新服务状态' })).toBeTruthy();
  expect(api.call.mock.calls[2]).toEqual(['get_sms_service_onboarding', { product: 'all' }]);
  expect(api.call.mock.calls.filter(([name]) => name === 'submit_sms_service_onboarding')).toHaveLength(1);
});
