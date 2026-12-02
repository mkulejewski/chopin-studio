export function reviewPages(
  measures: Element[],
  sourcePageCount: number | null,
  audiverisEnds: number[],
) {
  const openingPart = measures[0]?.parentElement;
  const bars = measures.filter(
    (measure) => measure.parentElement === openingPart,
  );
  const xmlEnds = bars.flatMap((measure, index) =>
    index && measure.querySelector(':scope > print[new-page="yes"]')
      ? [index]
      : [],
  );
  xmlEnds.push(bars.length);
  if (xmlEnds.length === sourcePageCount) {
    return { ends: xmlEnds, followsSource: true };
  }

  // The sheet counters refer to Audiveris's measure numbers. Some stacks
  // may be absent from the export, including the first at a page break.
  const numbers = bars.map((bar) => Number(bar.getAttribute("number") ?? NaN));
  if (
    audiverisEnds.length === sourcePageCount &&
    numbers.every(
      (number, index) =>
        Number.isSafeInteger(number) &&
        number >= 0 &&
        (index === 0 || number > numbers[index - 1]),
    ) &&
    numbers[numbers.length - 1] <= audiverisEnds[audiverisEnds.length - 1]
  ) {
    const ends = audiverisEnds.map(
      (number) => numbers.filter((measure) => measure <= number).length,
    );
    if (xmlEnds.every((end) => ends.includes(end))) {
      return { ends, followsSource: true };
    }
  }

  return { ends: xmlEnds, followsSource: false };
}

export function partOrdinal(measure: Element) {
  return [...measure.parentElement!.children].indexOf(measure) + 1;
}
