import { useState } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider, onlineManager } from '@tanstack/react-query';
import { SearchSelect, type Choice, type LoadChoices } from '../components/SearchSelect';

const actorCompany = 'qa-actor:qa-company';
let previouslyOnline = true;
beforeEach(() => { previouslyOnline = onlineManager.isOnline(); onlineManager.setOnline(true); });
afterEach(() => onlineManager.setOnline(previouslyOnline));

function Draft({ warehouses, formulas, cancel }: { warehouses: LoadChoices; formulas: LoadChoices; cancel: () => void }) {
  const [warehouse, setWarehouse] = useState<Choice | null>(null), [formula, setFormula] = useState<Choice | null>(null);
  return <form onSubmit={event => event.preventDefault()}>
    <SearchSelect label="Gudang" value={warehouse} onChange={setWarehouse} load={warehouses} scope={actorCompany + ':warehouse'} />
    <SearchSelect label="Produk dan formula" value={formula} onChange={setFormula} load={formulas} scope={actorCompany + ':formula'} />
    <button type="button" onClick={cancel}>Batal</button>
  </form>;
}
function Reuse({ warehouses, formulas }: { warehouses: LoadChoices; formulas: LoadChoices }) {
  const [visible, setVisible] = useState(true), [version, setVersion] = useState(1);
  return <>{visible ? <Draft key={version} warehouses={warehouses} formulas={formulas} cancel={() => setVisible(false)} /> : <button onClick={() => setVisible(true)}>Tambah Konversi</button>}
    <button onClick={() => setVersion(value => value + 1)}>Ganti instance formulir</button></>;
}
function setup() {
  let formulaReads = 0;
  const warehouses = vi.fn<LoadChoices>(async (_q, page) => ({ page, more: false, items: [{ value: 'warehouse-a', label: 'Gudang A' }] }));
  const formulas = vi.fn<LoadChoices>(async (_q, page) => ({ page, more: false, items: [{ value: 'formula-a', label: 'Formula A pembacaan ' + ++formulaReads }] }));
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: 0, staleTime: 0, refetchOnWindowFocus: false } } });
  render(<QueryClientProvider client={client}><Reuse warehouses={warehouses} formulas={formulas} /></QueryClientProvider>);
  return { client, warehouses, formulas, user: userEvent.setup() };
}
async function chooseWarehouse(user: ReturnType<typeof userEvent.setup>) {
  await user.click(screen.getByRole('combobox', { name: 'Gudang' }));
  await user.click(await screen.findByRole('option', { name: 'Gudang A' }));
}
async function chooseFormula(user: ReturnType<typeof userEvent.setup>, read: number) {
  await user.click(screen.getByRole('combobox', { name: 'Produk dan formula' }));
  await user.click(await screen.findByRole('option', { name: 'Formula A pembacaan ' + read }));
}

describe('Batal/remount catalogue reads with gcTime0 (pure unit, online)', () => {
  it('reloads both catalogues after Batal, actual cache collection and a second fresh draft', async () => {
    const { user, client, warehouses, formulas } = setup();
    await chooseWarehouse(user); await chooseFormula(user, 1);
    await user.click(screen.getByRole('button', { name: 'Batal' }));
    await waitFor(() => expect(client.getQueryCache().findAll({ queryKey: ['lajur-choice'] })).toHaveLength(0));
    await user.click(screen.getByRole('button', { name: 'Tambah Konversi' }));
    expect(screen.getByRole('combobox', { name: 'Produk dan formula' })).toHaveValue('');
    await chooseWarehouse(user); await chooseFormula(user, 2);
    expect(warehouses).toHaveBeenCalledTimes(2); expect(formulas).toHaveBeenCalledTimes(2);
  });
  it('reloads the formula after direct unmount/remount with the same scope and QueryClient', async () => {
    const { user, formulas } = setup();
    await chooseWarehouse(user); await chooseFormula(user, 1);
    await user.click(screen.getByRole('button', { name: 'Ganti instance formulir' }));
    expect(screen.getByRole('combobox', { name: 'Produk dan formula' })).toHaveValue('');
    await chooseWarehouse(user); await chooseFormula(user, 2);
    expect(formulas).toHaveBeenCalledTimes(2);
    expect(screen.getByRole('combobox', { name: 'Produk dan formula' })).toHaveValue('Formula A pembacaan 2');
  });
});
