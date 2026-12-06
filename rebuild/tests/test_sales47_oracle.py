"""Small arithmetic oracle tests, not writer/database/browser success evidence."""
import unittest

from sales47_oracle import (Event, Layer, ReturnBucket, balances, consume,
                            historical_share, money, phased_60_40, quantity,
                            tax_777_fixture)


class ReturnArithmetic(unittest.TestCase):
    def bucket(self, amount="5", cost="55000"):
        return ReturnBucket("QA-A", "shipment-v1", "item-A", quantity(amount), money(cost))

    def test_historical_fifo_item_cost_is_proportional_not_latest_price(self):
        sold, _ = consume((Layer(quantity("4"), money("40000")),
                           Layer(quantity("6"), money("90000"))), quantity("5"), "FIFO")
        self.assertEqual(sold, money("55000"))
        bucket = self.bucket()
        actual = []
        for amount in ("2", "1", "2"):
            cost, bucket = bucket.take(quantity(amount))
            actual.append(cost)
        self.assertEqual(actual, [money("22000"), money("11000"), money("22000")])
        self.assertEqual((bucket.remaining_quantity, bucket.remaining_cost), (0, 0))

    def test_average_original_cost_and_three_returns(self):
        original, _ = consume((Layer(quantity("4"), money("40000")),
                               Layer(quantity("6"), money("90000"))), quantity("5"), "AVERAGE")
        self.assertEqual(original, money("65000"))
        bucket = self.bucket(cost="65000")
        actual = []
        for amount in ("2", "1", "2"):
            cost, bucket = bucket.take(quantity(amount))
            actual.append(cost)
        self.assertEqual(actual, [money("26000"), money("13000"), money("26000")])

    def test_ten_sen_seven_micro_last_return_carries_residue(self):
        bucket = ReturnBucket("QA-A", "shipment-v1", "micro", 7, 10)
        costs = []
        for amount in (2, 2, 3):
            cost, bucket = bucket.take(amount)
            costs.append(cost)
        self.assertEqual(costs, [3, 3, 4])
        self.assertEqual((bucket.returned_quantity, bucket.returned_cost), (7, 10))

    def test_positive_micro_quantity_may_have_zero_cost(self):
        bucket = ReturnBucket("QA-A", "shipment-v1", "micro", 3, 1)
        costs = []
        for _ in range(3):
            cost, bucket = bucket.take(1)
            costs.append(cost)
        self.assertEqual(costs, [0, 1, 0])
        cost, after = self.bucket(cost="0").take(quantity("5"))
        self.assertEqual((cost, after.remaining_cost), (0, 0))

    def test_source_cap_is_shared_not_reset_for_another_linked_invoice(self):
        cost, after = self.bucket().take(quantity("4"))
        self.assertEqual(cost, money("44000"))
        self.assertEqual(after.remaining_quantity, quantity("1"))
        with self.assertRaises(ValueError):
            after.take(quantity("4"))
        self.assertEqual(after.remaining_quantity, quantity("1"))

    def test_invalid_quantity_precision_and_damaged_return_are_not_guessed(self):
        for value in (True, 1.0, 0, -1, quantity("6")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.bucket().take(value)
        for value in ("0.0000001", "NaN", "Infinity", "-1"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                quantity(value)
        with self.assertRaises(ValueError):
            money("0.001")
        with self.assertRaises(ValueError):
            self.bucket().take(quantity("1"), condition="damaged")

    def test_invalid_bucket_and_methods_rejected(self):
        for kwargs in (dict(returned_quantity=quantity("6")),
                       dict(returned_cost=1),
                       dict(returned_quantity=quantity("5"), returned_cost=0)):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                ReturnBucket("QA-A", "shipment-v1", "A", quantity("5"), money("55000"), **kwargs)
        with self.assertRaises(ValueError):
            consume((Layer(1, 0),), 1, "CURRENT_PRICE")
        with self.assertRaises(ValueError):
            consume((Layer(1, 0),), 2, "FIFO")

    def test_fraction_half_up_and_full_take(self):
        self.assertEqual(historical_share(2, 1, 1), 1)
        self.assertEqual(historical_share(7, 10, 7), 10)

    def test_small_complete_return_partitions_conserve_every_sen(self):
        for units in range(1, 10):
            for cost in range(10):
                bucket = ReturnBucket("QA-A", "shipment-v1", "micro", units, cost)
                recovered = []
                for _ in range(units):
                    part, bucket = bucket.take(1)
                    recovered.append(part)
                self.assertEqual(sum(recovered), cost)
                self.assertTrue(all(part >= 0 for part in recovered))
                self.assertEqual((bucket.remaining_quantity, bucket.remaining_cost), (0, 0))

    def test_new_fifo_return_does_not_rewrite_earlier_sources(self):
        existing = (Layer(quantity("5"), money("75000")),
                    Layer(quantity("5"), money("100000")))
        cost, _ = self.bucket().take(quantity("2"))
        following = existing + (Layer(quantity("2"), cost),)
        used, left = consume(following, quantity("6"), "FIFO")
        self.assertEqual(used, money("95000"))
        self.assertEqual(sum(x.cost for x in left), money("102000"))
        self.assertEqual(existing[0], Layer(quantity("5"), money("75000")))

    def test_average_return_merges_with_current_destination_pool(self):
        cost, _ = self.bucket(cost="65000").take(quantity("2"))
        used, left = consume((Layer(quantity("10"), money("165000")),
                              Layer(quantity("2"), cost)), quantity("3"), "AVERAGE")
        self.assertEqual(used, money("47750"))
        self.assertEqual(left, (Layer(quantity("9"), money("143250")),))

    def test_separate_tenant_and_item_buckets_do_not_share_capacity(self):
        a = self.bucket()
        b = ReturnBucket("QA-B", "shipment-v1", "item-A", quantity("5"), money("95000"))
        c = ReturnBucket("QA-A", "shipment-v1", "item-B", quantity("5"), money("25000"))
        _, after = a.take(quantity("5"))
        self.assertEqual(after.remaining_quantity, 0)
        self.assertEqual((b.remaining_cost, c.remaining_cost), (money("95000"), money("25000")))

    def test_uninvolved_warehouse_does_not_enter_selected_destination_pool(self):
        warehouses = {
            "G1": (Layer(quantity("10"), money("165000")),),
            "G2": (Layer(quantity("4"), money("80000")),),
        }
        original_g2 = warehouses["G2"]
        recovered, _ = self.bucket(cost="65000").take(quantity("2"))
        cost, after = consume(warehouses["G1"] + (Layer(quantity("2"), recovered),),
                              quantity("3"), "AVERAGE")
        self.assertEqual((cost, after), (money("47750"), (Layer(quantity("9"), money("143250")),)))
        self.assertEqual(warehouses["G2"], original_g2)


class ReviewedFinancialScenarios(unittest.TestCase):
    def test_phased_december_cutoff_and_january_invoicing(self):
        for method, first, second in (("FIFO", "16000000", "12000000"),
                                      ("AVERAGE", "16800000", "11200000")):
            with self.subTest(method=method):
                result = phased_60_40(method)
                self.assertEqual((result["a_cost"], result["b_cost"]), (money(first), money(second)))
                december = balances(result["events"], "2026-12-31")
                self.assertEqual(december["revenue"], -money("24000000"))
                self.assertEqual(december["cogs"], money(first))
                self.assertEqual(december["unbilled"], money("24000000"))
                self.assertEqual(december["advance_net"], -money("5000000"))
                self.assertNotIn("receivable", december)
                self.assertEqual(sum(x.quantity for x in result["after_a"]), quantity("1000"))
                self.assertEqual(sum(x.cost for x in result["after_a"]), money(second))
                invoice_only = balances(result["events"][4:5], "2027-01-02")
                self.assertEqual(invoice_only, {"receivable": money("24000000"), "unbilled": -money("24000000")})
                january = balances(result["events"], "2027-01-05")
                for account, amount in dict(bank="28000000", receivable="12000000", cogs="28000000").items():
                    self.assertEqual(january[account], money(amount))
                self.assertEqual(january["revenue"], -money("40000000"))
                for absent in ("unbilled", "advance_net", "inventory", "vat"):
                    self.assertNotIn(absent, january)
                self.assertEqual(result["ending"], ())

    def test_return_after_paid_b_keeps_a_receivable_and_refunds_separate(self):
        for method, recovered, net_cost in (("FIFO", "3000000", "25000000"),
                                            ("AVERAGE", "2800000", "25200000")):
            with self.subTest(method=method):
                result = phased_60_40(method, with_return=True)
                self.assertEqual(result["return_cost"], money(recovered))
                self.assertEqual(result["ending"], (Layer(quantity("250"), money(recovered)),))
                before_refund = balances(result["events"], "2027-01-06")
                self.assertEqual(before_refund["customer_credit"], -money("4000000"))
                after_one = balances(result["events"], "2027-01-07")
                self.assertEqual(after_one["customer_credit"], -money("2000000"))
                final = balances(result["events"], "2027-01-08")
                self.assertEqual(final["bank"], money("24000000"))
                self.assertEqual(final["receivable"], money("12000000"))
                self.assertEqual(final["revenue"], -money("36000000"))
                self.assertEqual(final["cogs"], money(net_cost))
                self.assertEqual(final["inventory"], money(recovered))
                self.assertNotIn("customer_credit", final)
                for refund in result["events"][-2:]:
                    self.assertEqual({a for a, _ in refund.lines}, {"customer_credit", "bank"})

    def test_reviewed_tax_fixture_has_one_vat_and_no_second_cash_on_apply(self):
        events = tax_777_fixture()
        december = balances(events, "2026-12-31")
        self.assertEqual(december["vat"], -money("110000"))
        self.assertEqual(december["advance_net"], -money("300000"))
        self.assertEqual(december["advance_tax_clearing"], -money("33000"))
        final = balances(events, "2027-01-02")
        self.assertEqual(final, dict(bank=money("333000"), revenue=-money("1000000"),
                                     vat=-money("110000"), receivable=money("777000")))
        self.assertNotIn("bank", {a for a, _ in events[-1].lines})

    def test_each_event_is_balanced_and_invalid_journal_is_rejected(self):
        for result in (phased_60_40("FIFO", with_return=True), phased_60_40("AVERAGE")):
            for event in result["events"]:
                self.assertEqual(sum(value for _, value in event.lines), 0)
        for lines in ((("bank", 1),), (("bank", 0), ("advance", 0)),
                      (("bank", True), ("advance", -1))):
            with self.subTest(lines=lines), self.assertRaises(ValueError):
                Event("2026-12-31", "bad", lines)


if __name__ == "__main__":
    unittest.main()
