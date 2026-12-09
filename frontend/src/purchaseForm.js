// Field IDs match the paths Python returns with validation errors.
export const steps = [
  {
    label: 'Purchase',
    heading: 'What are you buying?',
    hint: 'Use fictional values in USD. Enter the full price you would pay this month.',
    fields: [
      { id: 'purchase.name', label: 'Item name', format: 'name' },
      { id: 'purchase.price', label: 'Total price', format: 'positive' },
    ],
  },
  {
    label: 'Budget',
    heading: 'What’s your monthly budget?',
    hint: 'Enter recurring expenses separately from debt payments. Enter 0 for any required amount you don’t have.',
    fields: [
      { id: 'profile.income', label: 'Monthly take-home income' },
      { id: 'profile.expenses', label: 'Monthly recurring expenses' },
      { id: 'profile.minimum_debt_payment', label: 'Minimum monthly debt payments' },
      { id: 'profile.total_debt', label: 'Total debt balance (optional)', format: 'optional' },
    ],
  },
  {
    label: 'Checking & savings',
    heading: 'Checking and savings',
    hint: 'See what the purchase leaves in checking and how it affects any planned savings.',
    fields: [{ id: 'profile.checking', label: 'Available checking for this purchase' }],
  },
  { label: 'Result', fields: [] },
];

export const BUDGET_STEP = 1;
export const CHECKING_STEP = 2;
export const RESULT_STEP = 3;

export const savingsFields = [
  { id: 'goal.name', label: 'Goal name', format: 'name' },
  { id: 'profile.savings', label: 'Current savings' },
  { id: 'goal.target', label: 'Savings target', format: 'positive' },
  { id: 'goal.contribution', label: 'Planned monthly contribution' },
];

export const emptyForm = {
  profile: { income: '', expenses: '', minimum_debt_payment: '', checking: '', savings: '', total_debt: '' },
  goalEnabled: false,
  goal: { name: '', target: '', contribution: '' },
  purchase: { name: '', price: '' },
};

// Up to nine whole digits and two decimal places. Python checks the same rule on submit.
const MONEY_FORMAT = /^[0-9]{1,9}(?:\.[0-9]{1,2})?$/;

const dollarFormat = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });

export function formatDollars(amount) {
  // Python already calculated the result. This only changes how it looks on screen.
  return dollarFormat.format(Number(amount)).replace(/^-/, '−');
}

function validateField(value, format) {
  const text = value.trim();
  if (format === 'name') {
    // Spreading the string counts characters the same way Python does.
    if (!text || [...text].length > 80) return 'Enter a name with 1 to 80 characters.';
    return '';
  }
  if (format === 'optional' && !text) return '';
  if (format === 'positive' && (!text || /^0+(?:\.0+)?$/.test(text))) {
    return 'Enter an amount of at least $0.01.';
  }
  if (!text) return 'Enter an amount. If you have none, enter 0.';
  if (!MONEY_FORMAT.test(text)) {
    return 'Enter an amount from $0.00 to $999,999,999.99 with up to two decimal places. Leave out commas and the dollar sign.';
  }
  return '';
}

export function findFieldError(fields, form) {
  for (const field of fields) {
    const [group, name] = field.id.split('.');
    const message = validateField(form[group][name], field.format);
    if (message) return { field: field.id, label: field.label, message };
  }
  return null;
}

export function findStepForField(fieldId, goalEnabled) {
  if (goalEnabled && savingsFields.some((field) => field.id === fieldId)) {
    return CHECKING_STEP;
  }
  for (const [stepNumber, step] of steps.entries()) {
    if (step.fields.some((field) => field.id === fieldId)) return stepNumber;
  }
  return -1;
}

export function makePurchaseRequest(form) {
  return {
    profile: {
      ...form.profile,
      savings: form.goalEnabled ? form.profile.savings : '0',
      total_debt: form.profile.total_debt.trim(),
    },
    purchase: form.purchase,
    goal: form.goalEnabled ? form.goal : null,
  };
}
