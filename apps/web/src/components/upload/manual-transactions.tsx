"use client";

import { useState } from "react";
import { Plus, Trash2, DollarSign } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export interface ManualTransaction {
  id: string;
  amount: number;
  category: string;
  subcategory?: string;
  merchant: string;
}

interface ManualTransactionsProps {
  transactions: ManualTransaction[];
  onTransactionsChange: (transactions: ManualTransaction[]) => void;
  disabled?: boolean;
}

// Category structure with subcategories
const CATEGORIES = [
  {
    name: "Housing",
    value: "housing",
    subcategories: ["Rent", "Mortgage", "Property Tax", "HOA Fees", "Home Repairs"],
  },
  {
    name: "Utilities",
    value: "utilities",
    subcategories: ["Electric", "Gas", "Water", "Internet", "Phone"],
  },
  {
    name: "Groceries",
    value: "groceries",
    subcategories: ["Supermarket", "Farmers Market", "Bulk Store"],
  },
  {
    name: "Dining",
    value: "dining",
    subcategories: ["Restaurants", "Fast Food", "Coffee Shops", "Delivery"],
  },
  {
    name: "Transportation",
    value: "transportation",
    subcategories: ["Gas", "Parking", "Public Transit", "Rideshare", "Car Payment", "Car Insurance"],
  },
  {
    name: "Entertainment",
    value: "entertainment",
    subcategories: ["Movies", "Concerts", "Games", "Sports", "Hobbies"],
  },
  {
    name: "Shopping",
    value: "shopping",
    subcategories: ["Clothing", "Electronics", "Home Goods", "Online Shopping"],
  },
  {
    name: "Healthcare",
    value: "healthcare",
    subcategories: ["Doctor", "Pharmacy", "Dental", "Vision", "Gym"],
  },
  {
    name: "Subscriptions",
    value: "subscriptions",
    subcategories: ["Streaming", "Software", "Memberships", "News/Magazines"],
  },
  {
    name: "Insurance",
    value: "insurance",
    subcategories: ["Health Insurance", "Life Insurance", "Home Insurance"],
  },
  {
    name: "Debt Payment",
    value: "debt_payment",
    subcategories: ["Credit Card", "Student Loan", "Personal Loan"],
  },
  {
    name: "Personal Care",
    value: "personal_care",
    subcategories: ["Haircut", "Spa", "Cosmetics"],
  },
  {
    name: "Education",
    value: "education",
    subcategories: ["Tuition", "Books", "Courses", "Supplies"],
  },
  {
    name: "Travel",
    value: "travel",
    subcategories: ["Flights", "Hotels", "Vacation"],
  },
  {
    name: "Other",
    value: "other",
    subcategories: ["Gifts", "Donations", "Fees", "Miscellaneous"],
  },
];

export function ManualTransactions({
  transactions,
  onTransactionsChange,
  disabled,
}: ManualTransactionsProps) {
  const [amount, setAmount] = useState("");
  const [category, setCategory] = useState("");
  const [subcategory, setSubcategory] = useState("");
  const [merchant, setMerchant] = useState("");
  const [isExpanded, setIsExpanded] = useState(false);

  const selectedCategory = CATEGORIES.find((c) => c.value === category);

  const handleAdd = () => {
    if (!amount || !category) return;

    const newTransaction: ManualTransaction = {
      id: `manual_${Date.now()}`,
      amount: parseFloat(amount),
      category,
      subcategory: subcategory || undefined,
      merchant: merchant || subcategory || selectedCategory?.name || "Manual Entry",
    };

    onTransactionsChange([...transactions, newTransaction]);

    // Reset form
    setAmount("");
    setSubcategory("");
    setMerchant("");
  };

  const handleRemove = (id: string) => {
    onTransactionsChange(transactions.filter((t) => t.id !== id));
  };

  const totalManual = transactions.reduce((sum, t) => sum + t.amount, 0);

  return (
    <Card className="border-dashed">
      <CardHeader className="pb-3">
        <button
          type="button"
          onClick={() => setIsExpanded(!isExpanded)}
          className="flex items-center justify-between w-full text-left"
          disabled={disabled}
        >
          <CardTitle className="text-base flex items-center gap-2">
            <Plus className="w-4 h-4" />
            Add Missing Transactions
            {transactions.length > 0 && (
              <span className="text-sm font-normal text-muted-foreground">
                ({transactions.length} added, ${totalManual.toLocaleString()})
              </span>
            )}
          </CardTitle>
          <span className="text-sm text-muted-foreground">
            {isExpanded ? "Hide" : "Show"}
          </span>
        </button>
      </CardHeader>

      {isExpanded && (
        <CardContent className="space-y-4">
          <p className="text-sm text-muted-foreground">
            Add any expenses not captured in your uploaded files.
          </p>

          {/* Input Form */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
            {/* Amount */}
            <div className="relative">
              <span className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground">
                $
              </span>
              <Input
                type="number"
                placeholder="Amount"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                className="pl-7"
                disabled={disabled}
              />
            </div>

            {/* Category */}
            <select
              value={category}
              onChange={(e) => {
                setCategory(e.target.value);
                setSubcategory("");
              }}
              className="h-9 rounded-md border border-input bg-background px-3 text-sm"
              disabled={disabled}
            >
              <option value="">Select Category</option>
              {CATEGORIES.map((cat) => (
                <option key={cat.value} value={cat.value}>
                  {cat.name}
                </option>
              ))}
            </select>

            {/* Subcategory */}
            <select
              value={subcategory}
              onChange={(e) => setSubcategory(e.target.value)}
              className="h-9 rounded-md border border-input bg-background px-3 text-sm"
              disabled={disabled || !category}
            >
              <option value="">Subcategory (optional)</option>
              {selectedCategory?.subcategories.map((sub) => (
                <option key={sub} value={sub}>
                  {sub}
                </option>
              ))}
            </select>

            {/* Add Button */}
            <Button
              type="button"
              onClick={handleAdd}
              disabled={disabled || !amount || !category}
              className="w-full"
            >
              <Plus className="w-4 h-4 mr-1" />
              Add
            </Button>
          </div>

          {/* Optional: Custom merchant name */}
          <div>
            <Input
              type="text"
              placeholder="Merchant/Description (optional)"
              value={merchant}
              onChange={(e) => setMerchant(e.target.value)}
              className="max-w-md"
              disabled={disabled}
            />
          </div>

          {/* List of Added Transactions */}
          {transactions.length > 0 && (
            <div className="space-y-2 mt-4">
              <p className="text-sm font-medium">Added Transactions:</p>
              <div className="space-y-2">
                {transactions.map((t) => (
                  <div
                    key={t.id}
                    className="flex items-center justify-between p-2 bg-muted rounded-lg text-sm"
                  >
                    <div className="flex items-center gap-3">
                      <DollarSign className="w-4 h-4 text-muted-foreground" />
                      <span className="font-medium">${t.amount.toLocaleString()}</span>
                      <span className="text-muted-foreground">
                        {CATEGORIES.find((c) => c.value === t.category)?.name}
                        {t.subcategory && ` › ${t.subcategory}`}
                      </span>
                      {t.merchant && t.merchant !== t.subcategory && (
                        <span className="text-muted-foreground">• {t.merchant}</span>
                      )}
                    </div>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() => handleRemove(t.id)}
                      disabled={disabled}
                    >
                      <Trash2 className="w-4 h-4 text-destructive" />
                    </Button>
                  </div>
                ))}
              </div>

              <div className="flex justify-between pt-2 border-t text-sm">
                <span className="font-medium">Total Added:</span>
                <span className="font-bold">${totalManual.toLocaleString()}</span>
              </div>
            </div>
          )}
        </CardContent>
      )}
    </Card>
  );
}
